import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, number, type Artifact, type Result, type Value } from './api'
import type { PageContext } from './main'
import { Chart, DataTable, ErrorBox, Panel } from './ui'

type Stats = Record<string, Value>
type Anomalies = {flagged:number; observations:number; lower:number; upper:number; sample:{row:number;value:number}[]}
type Temporal = {rows:{_period:string;value:number;records:number;moving_average_3:number|null;change_percent:number|null}[];missing_policy:string}

export function Inspections({ctx}: {ctx:PageContext}) {
  const dataset=ctx.dataset!
  const numeric=dataset.schema.filter(col=>col.role==='numeric')
  const dates=dataset.schema.filter(col=>col.role==='temporal')
  const [tab,setTab]=useState(dates.length?'temporal':'anomalies')
  const [method,setMethod]=useState('pearson')
  const [x,setX]=useState(numeric[0]?.name || dataset.schema[0]?.name)
  const [y,setY]=useState(numeric[1]?.name || dataset.schema[1]?.name || '')
  const [groupA,setGroupA]=useState('')
  const [groupB,setGroupB]=useState('')
  const [column,setColumn]=useState(numeric[0]?.name || '')
  const [outlierMethod,setOutlierMethod]=useState('iqr')
  const [sensitivity,setSensitivity]=useState('1.5')
  const [grain,setGrain]=useState('month')
  const [date,setDate]=useState(dates[0]?.name || '')
  const [metric,setMetric]=useState(numeric[0]?.name || '')
  const [stats,setStats]=useState<Stats>()
  const [anomalies,setAnomalies]=useState<Anomalies>()
  const [temporal,setTemporal]=useState<Temporal>()
  const [error,setError]=useState<unknown>()
  const [busy,setBusy]=useState(false)
  async function run() {
    setError(undefined);setBusy(true)
    const url=ctx.base+'/datasets/'+dataset.id
    try {
      if(tab==='compare') setStats(await api(url+'/statistics/compare?'+new URLSearchParams({method,x,y,group_a:groupA,group_b:groupB})))
      else if(tab==='anomalies') setAnomalies(await api(url+'/anomalies?'+new URLSearchParams({column,method:outlierMethod,sensitivity})))
      else {const params=new URLSearchParams({date_column:date,grain});if(metric)params.set('metric',metric);setTemporal(await api(url+'/temporal?'+params))}
    } catch(err){setError(err);setStats(undefined);setAnomalies(undefined);setTemporal(undefined)} finally {setBusy(false)}
  }
  return <Panel title="Investigações" detail="Escolha um método e execute sobre o dataset ativo.">
    <div className="tabs">{[['temporal','Série temporal'],['anomalies','Anomalias'],['compare','Testes estatísticos']].map(([key,label])=><button key={key} className={tab===key?'selected':''} onClick={()=>{setTab(key);setError(undefined)}}>{label}</button>)}</div>
    <form className="panel-body stack" onSubmit={event=>{event.preventDefault();void run()}}>
      <div className="form-grid">{tab==='compare'?<>
        <label>Método<select value={method} onChange={event=>{setMethod(event.target.value);setStats(undefined)}}><option value="pearson">Pearson</option><option value="spearman">Spearman</option><option value="covariance">Covariância</option><option value="welch">Teste t de Welch</option><option value="mann_whitney">Mann–Whitney</option><option value="chi_square">Qui-quadrado e V de Cramér</option></select></label>
        <label>Variável X<select value={x} onChange={event=>{setX(event.target.value);setStats(undefined)}}>{dataset.schema.map(col=><option key={col.name}>{col.name}</option>)}</select></label>
        <label>Variável Y<select value={y} onChange={event=>{setY(event.target.value);setStats(undefined)}}>{dataset.schema.map(col=><option key={col.name}>{col.name}</option>)}</select></label>
        {['welch','mann_whitney'].includes(method)&&<><label>Grupo A<input required value={groupA} onChange={event=>{setGroupA(event.target.value);setStats(undefined)}}/></label><label>Grupo B<input required value={groupB} onChange={event=>{setGroupB(event.target.value);setStats(undefined)}}/></label></>}
      </>:tab==='anomalies'?<>
        <label>Coluna numérica<select value={column} onChange={event=>{setColumn(event.target.value);setAnomalies(undefined)}}>{numeric.map(col=><option key={col.name}>{col.name}</option>)}</select></label>
        <label>Método<select value={outlierMethod} onChange={event=>{setOutlierMethod(event.target.value);setSensitivity(event.target.value==='iqr'?'1.5':'3');setAnomalies(undefined)}}><option value="iqr">Intervalo interquartil</option><option value="z_score">Z-score</option><option value="modified_z">Z-score modificado (MAD)</option></select></label>
        <label>Sensibilidade<input required type="number" min=".1" max="10" step=".1" value={sensitivity} onChange={event=>{setSensitivity(event.target.value);setAnomalies(undefined)}}/></label>
      </>:<>
        <label>Data<select value={date} onChange={event=>{setDate(event.target.value);setTemporal(undefined)}}>{dates.map(col=><option key={col.name}>{col.name}</option>)}</select></label>
        <label>Granularidade<select value={grain} onChange={event=>{setGrain(event.target.value);setTemporal(undefined)}}><option value="day">Dia</option><option value="week">Semana</option><option value="month">Mês</option><option value="quarter">Trimestre</option><option value="year">Ano</option></select></label>
        <label>Métrica<select value={metric} onChange={event=>{setMetric(event.target.value);setTemporal(undefined)}}><option value="">Contagem de registros</option>{numeric.map(col=><option key={col.name}>{col.name}</option>)}</select></label>
      </>}</div>
      <div><button className="button primary" disabled={busy||(tab==='temporal'&&!date)||(tab==='anomalies'&&!column)}>{busy?'Calculando…':'Executar análise'}</button></div>
      <ErrorBox error={error}/>
      {tab==='compare'&&stats&&<DataTable result={{columns:['Medida','Resultado'],rows:Object.entries(stats).map(([key,val])=>[key,typeof val==='number'?(key==='p_value'&&val<.001?val===0?'Abaixo da precisão numérica':val.toExponential(3):number(val,5)):val])}}/>}
      {tab==='anomalies'&&anomalies&&<><p>{number(anomalies.flagged)} valores extremos potenciais em {number(anomalies.observations)} observações. Limites · {number(anomalies.lower,2)} a {number(anomalies.upper,2)}.</p><DataTable result={{columns:['Linha','Valor'],rows:anomalies.sample.map(item=>[item.row,item.value])}}/></>}
      {tab==='temporal'&&temporal&&<><p>{temporal.missing_policy}</p><Chart data={temporal.rows.map(item=>({label:item._period,value:item.value}))} type="line"/><DataTable result={{columns:['Período','Valor','Registros','Média móvel','Variação (%)'],rows:temporal.rows.map(item=>[item._period,item.value,item.records,item.moving_average_3,item.change_percent])}}/></>}
    </form>
  </Panel>
}

type Metric = Artifact<{dataset_id:string; definition:string; calculation?:{aggregation:string; column:string}}>

export function Semantics({ctx}: {ctx:PageContext}) {
  const [title,setTitle]=useState('')
  const [definition,setDefinition]=useState('')
  const [aggregation,setAggregation]=useState('')
  const [column,setColumn]=useState('*')
  const [error,setError]=useState<unknown>()
  const [saved,setSaved]=useState(false)
  const [result,setResult]=useState<Result>()
  const [busy,setBusy]=useState(false)
  const metrics=useQuery({queryKey:[ctx.base,'metric'],queryFn:()=>api<Metric[]>(ctx.base+'/artifacts/metric')})
  const scoped=metrics.data?.filter(metric=>metric.data.dataset_id===ctx.dataset?.id) || []
  const allowedColumns=ctx.dataset?.schema.filter(item=>['count','count_distinct'].includes(aggregation) ||
    item.role==='numeric' || (['min','max'].includes(aggregation) && item.role==='temporal')) || []
  async function add(){
    setSaved(false);setError(undefined)
    try {
      await api(ctx.base+'/artifacts/metric','POST',{title,data:{definition,dataset_id:ctx.dataset?.id,
        calculation:aggregation?{aggregation,column}:undefined}})
      setSaved(true);setTitle('');setDefinition('');await metrics.refetch()
    } catch(err){setError(err)}
  }
  async function execute(id:string){
    setBusy(true);setError(undefined);setResult(undefined)
    try {setResult(await api<Result>(ctx.base+'/metrics/'+id+'/execute','POST'))}
    catch(err){setError(err)} finally{setBusy(false)}
  }
  return <Panel title="Definições de negócio" detail={ctx.dataset?.name}>
    <form className="panel-body stack" onSubmit={event=>{event.preventDefault();void add()}}><div className="form-grid">
      <label>Métrica<input required maxLength={100} value={title} onChange={event=>setTitle(event.target.value)}/></label>
      <label>Definição confirmada<input required={!aggregation} maxLength={500} value={definition} onChange={event=>setDefinition(event.target.value)} placeholder="Fórmula, unidade e granularidade"/></label>
      <label>Cálculo<select value={aggregation} onChange={event=>{setAggregation(event.target.value);setColumn(event.target.value==='count'?'*':'')}}>
        <option value="">Somente definição</option><option value="count">Contagem</option><option value="count_distinct">Contagem distinta</option>
        <option value="sum">Soma</option><option value="avg">Média</option><option value="min">Mínimo</option><option value="max">Máximo</option>
      </select></label>
      {!!aggregation && <label>Coluna<select required value={column} onChange={event=>setColumn(event.target.value)}>
        <option value="">Selecione</option>{aggregation==='count'&&<option value="*">Registros</option>}
        {allowedColumns.map(item=><option key={item.name}>{item.name}</option>)}
      </select></label>}
    </div><div className="inline-actions"><button className="button secondary">Salvar definição</button>{saved&&<span role="status">Definição salva para este dataset.</span>}</div><ErrorBox error={error || metrics.error}/></form>
    {!!scoped.length&&<div className="simple-list">{scoped.map(item=>item.data.calculation?
      <button key={item.id} disabled={busy} onClick={()=>void execute(item.id)}><span><b>{item.title}</b><small>{item.data.definition || item.data.calculation.column}</small></span>Calcular</button>:
      <div key={item.id} className="panel-body"><strong>{item.title}</strong><p>{item.data.definition}</p></div>)}</div>}
    {result&&<div className="panel-body stack"><DataTable result={result}/><details><summary>Evidências da métrica</summary><pre>{result.sql}</pre>
      {result.evidence?.datasets.map(item=><small className="mono" key={item.id}>{item.table} · v{item.version} · {item.hash.slice(0,16)}</small>)}</details></div>}
  </Panel>
}
