import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowRight, BookOpen, ChartNoAxesCombined, CircleCheck, CodeXml, Cpu, Database, Download, FileText, Fingerprint, History, KeyRound, Plus, RefreshCw, Send, Sparkles } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { api, csv, download, number, quote, type AIAnswer, type Artifact, type Result } from './api'
import type { PageContext } from './main'
import { chartSVG, reportExport, type ReportSection } from './exports'
import { Semantics } from './inspections'
import { Busy, Chart, DataTable, Empty, ErrorBox, Intro, Metric, Panel } from './ui'

export function Assistant({ctx}: {ctx:PageContext}) {
  const [question,setQuestion]=useState('')
  const [consent,setConsent]=useState(false)
  const [error,setError]=useState<unknown>()
  const [busy,setBusy]=useState(false)
  const [selected,setSelected]=useState<AIAnswer>()
  const [staleAnswer,setStaleAnswer]=useState(false)
  const [reportSaved,setReportSaved]=useState(false)
  const conversations=useQuery({queryKey:[ctx.base,'conversation'],queryFn:()=>api<Artifact<AIAnswer>[]>(ctx.base+'/artifacts/conversation')})
  const suggestions=['Quantos registros estão disponíveis?','Quais colunas contêm valores ausentes?',
    ...(ctx.status?.configured && ctx.dataset?.table_name==='retail_sales' ? ['Qual foi a receita total?','Como a receita evoluiu por mês?'] : [])]
  async function submit(event:FormEvent) {
    event.preventDefault();setBusy(true);setError(undefined);setReportSaved(false)
    try {
      const answer=await api<AIAnswer>(ctx.base+'/ai','POST',{question,dataset_id:ctx.dataset?.id,consent})
      setSelected(answer);setStaleAnswer(false);setQuestion('');ctx.refresh()
    } catch(err){setError(err)} finally {setBusy(false)}
  }
  async function report() {
    if (!selected?.result?.sql) return
    try {await api(ctx.base+'/artifacts/report','POST',{title:selected.question.slice(0,100),data:{sql:selected.result.sql,description:'Consulta originada na IA Analítica.'}});setReportSaved(true);ctx.refresh()} catch(err){setError(err)}
  }
  return <>
    <Intro icon={Sparkles} title="IA Analítica" text="Faça perguntas sobre o dataset e confira as consultas e evidências produzidas pelo motor." actions={<span className={`tag ${ctx.status?.configured?'tag-green':'tag-amber'}`}><span className="status-dot"/>{ctx.status?.configured?'Groq configurado':'Groq não configurado'}</span>}/>
    <div className="assistant-layout"><Panel title="Histórico" detail="Perguntas neste workspace"><div className="simple-list">{conversations.data?.map(item=><button key={item.id} onClick={()=>{setSelected(item.data);setStaleAnswer(item.source_status==='stale');setReportSaved(false)}}><History size={16}/><span>{item.title}</span></button>)}</div>
      {!conversations.data?.length&&<Empty title="Nenhuma conversa"/>}</Panel>
      <Panel title={ctx.dataset?.name || 'Novo levantamento'} detail="Contexto da análise">
        {!ctx.status?.configured&&<div className="info-box"><KeyRound size={17}/><span>O provedor Groq precisa de uma chave para responder perguntas em linguagem natural. As duas perguntas sugeridas podem ser calculadas localmente.</span><button className="text-button" onClick={()=>ctx.navigate('modelos')}>Ver provedor <ArrowRight size={14}/></button></div>}
        <div className="panel-body stack">
          {!selected&&<div className="suggestions">{suggestions.map(item=><button className="button secondary" key={item} onClick={()=>setQuestion(item)}>{item}</button>)}</div>}
          {selected&&<article className="answer stack"><div className="answer-question"><Sparkles size={17}/><strong>{selected.question}</strong></div>
            {selected.clarification_required?<p>Especifique a métrica ou a dimensão que deseja analisar.</p>:selected.result&&<>
              <>{staleAnswer&&<p className="info-box">Evidência histórica. A fonte foi alterada ou removida.</p>}</><p>{selected.mode==='local'?'Resultado local':'Resultado calculado'} em {selected.dataset} · {number(selected.result.returned_rows)} linhas retornadas{selected.result.has_more?' (resultado parcial)':''}.</p>
              <DataTable result={selected.result}/>
              <details><summary>Evidências e SQL executado</summary><pre>{selected.result.sql}</pre><small className="mono">Execução: {selected.result.id}</small>
                {selected.result.evidence?.datasets.map(item=><div className="tag-row" key={item.id}><span className="tag">{item.table} · v{item.version}</span><span className="tag mono">{item.hash.slice(0,16)}</span></div>)}</details>
              <div className="inline-actions"><button className="button secondary" onClick={()=>ctx.openSQL(selected.result!.sql || '')}><CodeXml size={15}/> Abrir SQL Studio</button><button className="button secondary" onClick={()=>csv(selected.result!)}><Download size={15}/> Exportar</button><button className="button secondary" onClick={()=>void report()} disabled={staleAnswer}><BookOpen size={15}/> Adicionar a relatório</button>{reportSaved&&<span role="status">Relatório salvo.</span>}</div>
            </>}
          </article>}
          <form className="stack" onSubmit={submit}><label>Pergunta<textarea required minLength={3} maxLength={1000} value={question} onChange={event=>setQuestion(event.target.value)} placeholder="Ex.: Qual é a distribuição dos registros por categoria?"/></label>
            <label className="checkbox"><input type="checkbox" checked={consent} onChange={event=>setConsent(event.target.checked)}/> Autorizar envio do esquema, das definições de negócio e da pergunta à Groq.</label>
            <div className="inline-actions"><button className="button primary" disabled={!ctx.dataset || busy}><Send size={15}/>{busy?'Analisando…':'Enviar pergunta'}</button>{ctx.status&&<small>{number(ctx.status.tokens_today)} tokens contabilizados hoje</small>}</div></form>
          <ErrorBox error={error || conversations.error}/>
        </div>
      </Panel></div>
    {ctx.dataset && <Semantics key={ctx.dataset.id} ctx={ctx}/>}
  </>
}

type ChartSpec={dataset_id:string;x:string;metric:string;aggregation:string;type:string;color:string}
export function Charts({ctx}: {ctx:PageContext}) {
  const dataset=ctx.dataset
  const [x,setX]=useState(dataset?.schema.find(col=>col.name==='category')?.name || dataset?.schema[0]?.name || '')
  const [metric,setMetric]=useState(dataset?.schema.find(col=>col.name==='revenue')?.name || '*')
  const [aggregation,setAggregation]=useState(metric==='*'?'count':'sum')
  const [type,setType]=useState('bar')
  const [title,setTitle]=useState(dataset?.table_name==='retail_sales'?'Receita por categoria':'Registros por grupo')
  const [color,setColor]=useState(ctx.workspace.preferences.chart_color || '#9a7afb')
  const [result,setResult]=useState<Result>()
  const [error,setError]=useState<unknown>()
  const [busy,setBusy]=useState(false)
  const [editing,setEditing]=useState('')
  const [status,setStatus]=useState('')
  const [resultIsCurrent,setResultIsCurrent]=useState(false)
  const chartRef=useRef<HTMLDivElement>(null)
  const saved=useQuery({queryKey:[ctx.base,'chart'], queryFn:()=>api<Artifact<ChartSpec>[]>(ctx.base+'/artifacts/chart')})
  const chartData=(result?.rows||[]).map(row=>({label:String(row[0]??'Ausente'),value:Number(row[1])})).filter(item=>Number.isFinite(item.value))
  const spec={dataset_id:dataset?.id||'',x,metric,aggregation,type,color}
  function sqlFor(configuration:ChartSpec) {
    if (!dataset) return ''
    const dimension=quote(configuration.x)
    const measure=configuration.metric==='*'?'*':quote(configuration.metric)
    return `SELECT ${dimension} AS grupo, ${configuration.aggregation.toUpperCase()}(${measure}) AS valor FROM ${quote(dataset.table_name)} GROUP BY ${dimension} ORDER BY valor DESC LIMIT 30`
  }
  async function preview(configuration=spec) {
    setBusy(true);setError(undefined)
    try {setResult(await api<Result>(ctx.base+'/sql','POST',{sql:sqlFor(configuration),limit:30}));setResultIsCurrent(true);ctx.refresh()} catch(err){setError(err);setResult(undefined);setResultIsCurrent(false)} finally {setBusy(false)}
  }
  async function save(event:FormEvent) {
    event.preventDefault();setError(undefined);setStatus('')
    try {await api(ctx.base+'/artifacts/chart'+(editing?'/'+editing:''),editing?'PUT':'POST',{title,data:spec});setStatus('Visualização salva.');ctx.refresh()} catch(err){setError(err)}
  }
  function load(item:Artifact<ChartSpec>) {
    if (item.data.dataset_id!==dataset?.id) {setError(new Error('Selecione o dataset desta visualização antes de editar.'));return}
    setEditing(item.id);setTitle(item.title);setX(item.data.x);setMetric(item.data.metric);setAggregation(item.data.aggregation);setType(item.data.type);setColor(item.data.color)
    void preview(item.data)
  }
  async function addReport() {
    try {await api(ctx.base+'/artifacts/report','POST',{title,data:{description:'Agregação da visualização '+title,sql:sqlFor(spec),chart:spec}});setStatus('Relatório salvo.');ctx.refresh()}catch(err){setError(err)}
  }
  return <>
    <Intro icon={ChartNoAxesCombined} title="Visualizações" text="Configure um gráfico a partir de agregações calculadas no dataset ativo."/>
    {!dataset?<Panel><Empty title="Nenhum dataset ativo"/></Panel>:<div className="charts-layout">
      <Panel title="Configuração" detail={dataset.name}><form className="panel-body stack" onSubmit={save} onChange={()=>setResultIsCurrent(false)}>
        <label>Título<input required value={title} onChange={event=>setTitle(event.target.value)}/></label>
        <div className="form-grid">
          <label>Tipo<select value={type} onChange={event=>setType(event.target.value)}><option value="bar">Barras</option><option value="line">Linha</option><option value="area">Área</option><option value="pie">Rosca</option></select></label>
          <label>Dimensão<select value={x} onChange={event=>setX(event.target.value)}>{dataset.schema.map(item=><option key={item.name}>{item.name}</option>)}</select></label>
          <label>Métrica<select value={metric} onChange={event=>{setMetric(event.target.value);if (event.target.value==='*')setAggregation('count')}}><option value="*">Registros</option>{dataset.schema.filter(item=>item.role==='numeric').map(item=><option key={item.name}>{item.name}</option>)}</select></label>
          <label>Agregação<select value={aggregation} onChange={event=>setAggregation(event.target.value)}><option value="count">Contagem</option>{metric!=='*'&&<><option value="sum">Soma</option><option value="avg">Média</option></>}</select></label>
        </div>
        <label>Cor<input type="color" value={color} onChange={event=>setColor(event.target.value)}/></label>
        <div className="inline-actions"><button type="button" className="button secondary" disabled={busy} onClick={()=>void preview()}>Gerar prévia</button><button className="button primary">Salvar gráfico</button></div>
        {status&&<p role="status">{status}</p>}<ErrorBox error={error}/>
      </form></Panel>
      <Panel title={title} detail="Pré-visualização" actions={result&&<div className="inline-actions"><button className="button secondary" onClick={()=>csv(result,'visualizacao.csv')}><Download size={15}/> CSV</button><button className="button secondary" onClick={()=>download('visualizacao.svg',chartSVG(chartRef.current),'image/svg+xml')}>SVG</button></div>}>
        {busy?<Busy/>:result?<><div className="panel-body" ref={chartRef}><Chart data={chartData} type={type} color={color} height={300}/></div><div className="panel-body"><button className="button secondary" disabled={!resultIsCurrent} onClick={()=>void addReport()}>Adicionar a relatório</button></div></>:<Empty title="Gere uma prévia" text="Selecione uma dimensão e uma métrica para executar a agregação."/>}
      </Panel>
    </div>}
    <Panel title="Gráficos salvos" actions={editing&&<button className="button secondary" onClick={()=>{setEditing('');setStatus('Novo gráfico.')}}><Plus size={14}/> Novo gráfico</button>}>
      {saved.data?.length?<div className="simple-list">{saved.data.map(item=><button key={item.id} onClick={()=>load(item)}><ChartNoAxesCombined size={17}/><span>{item.title}</span><ArrowRight size={15}/></button>)}</div>:<Empty title="Nenhum gráfico salvo"/>}
    </Panel>
  </>
}

type ReportSpec={description:string;sql:string;chart?:ChartSpec;sections?:ReportSection[]}
export function Reports({ctx}: {ctx:PageContext}) {
  const reports=useQuery({queryKey:[ctx.base,'report'],queryFn:()=>api<Artifact<ReportSpec>[]>(ctx.base+'/artifacts/report')})
  const [selected,setSelected]=useState('')
  const [title,setTitle]=useState('')
  const [description,setDescription]=useState('')
  const [sections,setSections]=useState<ReportSection[]>([])
  const [query,setQuery]=useState('')
  const [result,setResult]=useState<Result>()
  const [chart,setChart]=useState<ChartSpec>()
  const [exportFormat,setExportFormat]=useState('html')
  const reportChart=useRef<HTMLDivElement>(null)
  const [error,setError]=useState<unknown>()
  const [busy,setBusy]=useState(false)
  const staleReport = reports.data?.some(item=>item.id===selected && item.source_status==='stale')
  function load(item:Artifact<ReportSpec>) {setSelected(item.id);setTitle(item.title);setDescription(item.data.description || '');setSections(item.data.sections || []);setQuery(item.data.sql || '');setChart(item.data.chart);setResult(undefined);setError(undefined)}
  async function save(event:FormEvent) {
    event.preventDefault();setError(undefined)
    try {const item=await api<Artifact<ReportSpec>>(ctx.base+'/artifacts/report'+(selected?'/'+selected:''),selected?'PUT':'POST',{title,data:{description,sql:query,chart,sections}});setSelected(item.id);ctx.refresh()}catch(err){setError(err)}
  }
  async function run() {
    setError(undefined);setBusy(true)
    try {setResult(await api<Result>(ctx.base+'/sql','POST',{sql:query,limit:100}));ctx.refresh()}catch(err){setError(err)}finally{setBusy(false)}
  }
  return <>
    <Intro icon={FileText} title="Relatórios" text="Organize análises, tabelas e evidências reproduzíveis no workspace." actions={<button className="button primary" onClick={()=>{setSelected('');setTitle('');setDescription('');setSections([]);setQuery('');setChart(undefined);setResult(undefined)}}><Plus size={16}/> Novo relatório</button>}/>
    <div className="assistant-layout"><Panel title="Relatórios do workspace"><div className="simple-list">{reports.data?.map(item=><button key={item.id} onClick={()=>load(item)}><FileText size={16}/><span>{item.title}</span><ArrowRight size={14}/></button>)}</div>
      {!reports.data?.length&&<Empty title="Nenhum relatório"/>}</Panel>
      <Panel title={selected?'Editar relatório':'Criar relatório'}><form className="panel-body stack" onSubmit={save}>
        <label>Título<input required value={title} onChange={event=>setTitle(event.target.value)} placeholder="Título da análise"/></label>
        <label>Descrição<textarea value={description} onChange={event=>setDescription(event.target.value)} placeholder="Contexto e interpretação"/></label>
        {sections.map((section,index)=><div className="stack" key={index}>
          <label>{`Título da seção ${index+1}`}<input required maxLength={120} value={section.title}
            onChange={event=>setSections(current=>current.map((item,i)=>i===index?{...item,title:event.target.value}:item))}/></label>
          <label>Texto da seção<textarea maxLength={2400} value={section.body}
            onChange={event=>setSections(current=>current.map((item,i)=>i===index?{...item,body:event.target.value}:item))}/></label>
          <div className="inline-actions">
            <button type="button" className="button secondary" disabled={index===0} onClick={()=>{
              setSections(current=>{const next=[...current];[next[index-1],next[index]]=[next[index],next[index-1]];return next})
            }}>Mover seção para cima</button>
            <button type="button" className="text-button" onClick={()=>setSections(current=>current.filter((_,i)=>i!==index))}>Remover seção</button>
          </div>
        </div>)}
        <div><button type="button" className="button secondary" disabled={sections.length>=12} onClick={()=>setSections(current=>[...current,{title:'', body:''}])}><Plus size={15}/> Adicionar seção</button></div>
        {staleReport&&<p className="info-box">A fonte deste relatório foi alterada ou removida. Revise a consulta e salve o relatório para vincular as fontes atuais.</p>}
        <label>Consulta SQL<textarea className="mono" value={query} onChange={event=>{setQuery(event.target.value);setResult(undefined)}} placeholder="SELECT …"/></label>
        <div className="inline-actions"><button className="button primary">Salvar relatório</button><button type="button" className="button secondary" disabled={!query.trim()||busy||staleReport} onClick={()=>void run()}><RefreshCw size={15}/>{busy?'Calculando…':'Calcular evidências'}</button>
          <label className="sr-only" htmlFor="report-format">Formato de exportação</label><select id="report-format" value={exportFormat} onChange={event=>setExportFormat(event.target.value)}><option value="html">HTML</option><option value="md">Markdown</option><option value="pdf">PDF (imprimir)</option><option value="csv" disabled={!result}>CSV</option><option value="json">JSON</option></select>
          <button type="button" className="button secondary" disabled={!title} onClick={()=>reportExport(exportFormat,title,description,query,result,chartSVG(reportChart.current),sections)}><Download size={15}/> Exportar</button></div>
        <ErrorBox error={error || reports.error}/>
      </form></Panel></div>
      {result&&<Panel title="Evidências do relatório" detail={`Execução ${result.id} · ${number(result.returned_rows)} linhas retornadas`}>
        <DataTable result={result}/>{chart&&<div className="panel-body" ref={reportChart}><Chart type={chart.type} color={chart.color} data={result.rows.map(row=>({label:String(row[0]),value:Number(row[1])})).filter(row=>Number.isFinite(row.value))}/></div>}</Panel>}
  </>
}

export function Models({ctx}: {ctx:PageContext}) {
  const status=ctx.status
  return <>
    <Intro icon={Cpu} title="Modelos de IA" text="Acompanhe o estado do provedor, o consumo e os limites locais." actions={<button className="button secondary" onClick={ctx.refresh}><RefreshCw size={15}/> Atualizar estado</button>}/>
    <Panel title="Groq" detail={status?.model || 'Modelo configurado no ambiente'} actions={<span className={`tag ${status?.configured?'tag-green':'tag-amber'}`}><span className="status-dot"/>{status?.configured?'Chave presente':'Sem chave'}</span>}>
      <div className="panel-body stack">{status?.configured?<div className="info-box"><CircleCheck size={17}/> A configuração foi detectada. Execute uma pergunta na IA Analítica para validar o provedor.</div>:
        <div className="info-box"><KeyRound size={17}/> Configure GROQ_API_KEY no ambiente para ativar Text-to-SQL. O modo local funciona sem credenciais.</div>}
        <div><button className="button secondary" onClick={()=>ctx.navigate('ia')}><Sparkles size={15}/> Abrir IA Analítica</button></div></div>
    </Panel>
    <div className="metrics-grid"><Metric icon={Activity} title="Tokens contabilizados" value={number(status?.tokens_today)} hint="Hoje, no workspace"/><Metric icon={Fingerprint} title="Limite de tokens" value={number(status?.daily_limit)} hint="Diário · compartilhado pela instância" tone="blue"/><Metric icon={Cpu} title="Solicitações" value={number(status?.requests_today)} hint={`${number(status?.errors_today)} erros hoje`} tone="green"/><Metric icon={Database} title="Reuso de planos" value={number(status?.cache_hits)} hint="Acertos de cache hoje" tone="amber"/></div>
    <Panel title="Observabilidade" detail="Métricas registradas pelo aplicativo"><div className="panel-body stack"><p>Última latência registrada: {status?.last_latency_ms == null ? 'sem medição' : `${number(status.last_latency_ms)} ms`}.</p><p>Limite diário de chamadas da instância · {number(status?.daily_request_limit)}.</p><p>A disponibilidade real do provedor é verificada ao executar uma solicitação autorizada.</p></div></Panel>
  </>
}
