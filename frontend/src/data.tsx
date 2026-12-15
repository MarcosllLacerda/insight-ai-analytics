import { ArrowLeft, ArrowRight, ChevronDown, ChevronRight, Database, Download, Files, Filter, FlaskConical, GitBranch, HardDrive, Layers3, Plus, Search, Settings2, ShieldCheck, Table2, Trash2, Upload, X } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { api, importFinished, number, shortDate, type Artifact, type Dataset, type ImportJob, type ImportResult, type Original, type Result, type Workspace } from './api'
import type { PageContext } from './main'
import { Inspections } from './inspections'
import { Busy, Chart, DatasetBadge, DataTable, Empty, ErrorBox, Intro, Metric, Panel } from './ui'

type DatasetView = {ctx: PageContext; dataset: Dataset}
const datasetPath = (ctx: PageContext, dataset: Dataset) => ctx.base + '/datasets/' + dataset.id
const storageSize = (bytes: number) => bytes < 1024 ? bytes + ' B' : number(bytes/1024, 1) + ' KiB'

function ImportDialog({ctx, close, initialRun}: {ctx: PageContext; close: () => void; initialRun: string}) {
  const [files, setFiles] = useState<File[]>([])
  const [results, setResults] = useState<ImportResult[]>([])
  const [busy, setBusy] = useState(!!initialRun)
  const [runID, setRunID] = useState(initialRun)
  const [retainOriginal, setRetainOriginal] = useState(false)
  const [submitted, setSubmitted] = useState(false)
  const [failure, setFailure] = useState<unknown>()
  const [options, setOptions] = useState(false)
  const [delimiter, setDelimiter] = useState('')
  const [encoding, setEncoding] = useState('utf-8')
  const [sheet, setSheet] = useState('')
  const [header, setHeader] = useState(true)
  const [types, setTypes] = useState<Record<string, string>>({})
  const progress = useQuery({
    queryKey: [ctx.base, 'import', runID],
    queryFn: () => api<ImportJob>(ctx.base+'/datasets/import/'+runID+'/status'),
    enabled: !!runID && (submitted || !!initialRun), refetchInterval: query =>
      busy && !importFinished(query.state.data?.stage || '') ? 400 : false,
  })
  useEffect(() => {
    if (!busy || !progress.data || !importFinished(progress.data.stage)) return
    const items = progress.data.results || []
    setResults(items)
    setBusy(false)
    if (!items.length && progress.data.stage !== 'completed') {
      setFailure(new Error(progress.data.stage === 'cancelled' ? 'Importação cancelada.' : 'Falha na importação.'))
    }
    const imported = items.find(item => item.dataset)?.dataset
    if (imported && submitted) ctx.select(imported.id)
    void ctx.refresh()
  }, [progress.data, busy, ctx, submitted])

  async function cancel() {
    try {
      const result = await api<{cancelled:boolean}>(ctx.base+'/datasets/import/'+runID+'/cancel','POST')
      if (!result.cancelled) setFailure(new Error('O lote ainda está sendo enviado ou já terminou.'))
      void progress.refetch()
    } catch(error) {setFailure(error)}
  }

  async function run(preview: boolean) {
    const id = crypto.randomUUID()
    setBusy(true); setFailure(undefined); setRunID(id); setSubmitted(false); setResults([])
    try {
      const form = new FormData()
      form.append('run_id', id)
      form.append('background', 'true')
      form.append('retain_original', String(retainOriginal))
      files.forEach(file => form.append('files', file))
      form.append('preview', String(preview)); form.append('encoding', encoding); form.append('header', String(header))
      if (delimiter) form.append('delimiter', delimiter)
      if (sheet.trim()) form.append('sheet', sheet.trim())
      if (Object.keys(types).length) form.append('column_types', JSON.stringify(types))
      await api<ImportJob>(ctx.base + '/datasets/import', 'POST', form)
      setSubmitted(true)
      void ctx.refresh()
    } catch (error) {
      setFailure(error)
      setBusy(false)
    }
  }
  return <div className="overlay"><section className="dialog large-dialog" role="dialog" aria-modal="true" aria-label="Importar dados">
    <div className="panel-heading"><div><h2>Importar dados</h2><p>Revise os arquivos antes de adicioná-los ao workspace.</p></div><button className="icon-button" onClick={close} disabled={busy && !submitted && !initialRun} aria-label="Fechar importação"><X size={20}/></button></div>
    <div className="dialog-body stack">
      {!initialRun && <><label className="dropzone" onDragOver={event => event.preventDefault()} onDrop={event => {event.preventDefault(); if (busy) return; setFiles(Array.from(event.dataTransfer.files)); setResults([]); setTypes({})}}>
        <Upload size={26}/><strong>Arraste arquivos ou clique para selecionar</strong><small>CSV, TSV, XLSX, XLS, JSON, JSON Lines e Parquet</small>
        <input type="file" disabled={busy} aria-label="Arquivos para importar" accept=".csv,.tsv,.xlsx,.xls,.json,.jsonl,.ndjson,.parquet" multiple onChange={event => {setFiles(Array.from(event.target.files || [])); setResults([]); setTypes({})}}/>
      </label>
      {!!files.length && <div className="tag-row">{files.map((file, i) => <span className="tag" key={i}>{file.name}</span>)}</div>}
      <button className="text-button" onClick={() => setOptions(value => !value)}><Settings2 size={15}/> Opções de leitura <ChevronDown size={14}/></button>
      {options && <div className="form-grid">
        <label>Delimitador<select value={delimiter} onChange={event => setDelimiter(event.target.value)}><option value="">Detectar</option><option value=",">Vírgula</option><option value=";">Ponto e vírgula</option><option value={'\t'}>Tabulação</option><option value="|">Barra vertical</option></select></label>
        <label>Codificação<select value={encoding} onChange={event => setEncoding(event.target.value)}><option>utf-8</option><option>utf-8-sig</option><option>latin-1</option><option>cp1252</option></select></label>
        <label>Planilha Excel<input value={sheet} onChange={event => setSheet(event.target.value)} placeholder="Primeira planilha"/></label>
        <label className="checkbox"><input type="checkbox" checked={header} onChange={event => setHeader(event.target.checked)}/> Primeira linha é cabeçalho</label>
      </div>}
      <label className="checkbox"><input type="checkbox" checked={retainOriginal} disabled={busy} onChange={event => setRetainOriginal(event.target.checked)}/> Conservar os arquivos originais neste workspace</label></>}
      {busy && <div role="status" className="info-box">
        {progress.data?.cancel_requested ? 'Cancelando o lote…' :
          progress.data?.filename ? `${progress.data.completed} de ${progress.data.total} concluídos · ${progress.data.filename}` :
          submitted || initialRun ? 'Aguardando processamento…' : 'Enviando arquivos…'}
      </div>}
      <ErrorBox error={failure || progress.error}/>
      {results.map(item => <div key={item.filename} className="import-result">
        <strong>{item.filename}</strong>{item.error ? <ErrorBox error={item.error}/> : <p>{number(item.accepted)} aceitos · {number(item.rejected ?? 0)} rejeitados · {number(item.transformed)} convertidos</p>}
        {!!item.sample?.length && <DataTable result={{columns: Object.keys(item.sample[0]), rows: item.sample.map(row => Object.values(row))}}/>}
        {files.length === 1 && !item.dataset && item.schema && <details><summary>Ajustar tipos</summary><div className="form-grid">{Object.entries(item.schema).map(([name, dtype]) => <label key={name}>{name}<select value={types[name] || ''} onChange={event => {const value = event.target.value; setTypes(prev => { const next = {...prev}; if (value) next[name] = value; else delete next[name]; return next })}}>
          <option value="">{dtype} (inferido)</option><option value="text">Texto</option><option value="integer">Inteiro</option><option value="decimal">Decimal</option><option value="date">Data</option><option value="boolean">Booleano</option>
        </select></label>)}</div></details>}
      </div>)}
    </div>
    <div className="dialog-actions">{busy && <button className="button secondary" onClick={()=>void cancel()}>Cancelar processamento</button>}<button className="button secondary" onClick={close} disabled={busy && !submitted && !initialRun}>{results.some(item => item.dataset) ? 'Concluir' : 'Fechar'}</button>{!initialRun && <><button className="button secondary" disabled={!files.length || busy} onClick={() => void run(true)}>Pré-visualizar</button><button className="button primary" disabled={!files.length || busy} onClick={() => void run(false)}><Upload size={15}/>{busy ? 'Processando…' : 'Importar'}</button></>}</div>
  </section></div>
}

function Transform({ctx, dataset}: DatasetView) {
  const [name, setName] = useState(dataset.name + ' derivado')
  const [action, setAction] = useState('deduplicate')
  const [column, setColumn] = useState(dataset.schema[0]?.name || '')
  const [value, setValue] = useState('')
  const [other, setOther] = useState(dataset.schema[1]?.name || '')
  const [relatedID, setRelated] = useState('')
  const related = ctx.datasets.find(item => item.id === relatedID)
  const [operator, setOperator] = useState('sum')
  const [preview, setPreview] = useState<Result>()
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const actions = {deduplicate:'Remover duplicidades',rename:'Renomear coluna',drop:'Remover coluna',cast:'Alterar tipo',sort:'Ordenar',normalize:'Padronizar texto',fill:'Preencher vazios',filter:'Filtrar por igualdade',calculate:'Calcular coluna',aggregate:'Agrupar e agregar',join:'Relacionar tabelas',union:'Combinar tabelas'}
  const needsValue = ['rename','cast','fill','filter','sort','calculate','aggregate'].includes(action)
  async function run(sample: boolean) {
    setError(undefined); setBusy(true)
    try {
      const payload = {name, preview: sample, operations: [{action, column, value, other_column: other, dataset_id: relatedID || null,
        operator: action === 'calculate' || action === 'aggregate' ? operator : null, output: value || null}]}
      const result = await api<Result | Dataset>(datasetPath(ctx, dataset) + '/transform', 'POST', payload)
      if ('rows' in result && 'columns' in result) setPreview(result)
      else if ('id' in result) {ctx.select(result.id); ctx.refresh(); setPreview(undefined)}
    } catch (err) {setError(err)} finally {setBusy(false)}
  }
  return <Panel title="Transformações" detail="Salve a operação em um dataset derivado.">
    <div className="panel-body stack"><div className="form-grid">
      <label>Operação<select value={action} onChange={event => {
        setAction(event.target.value); setOperator(event.target.value === 'calculate' ? 'multiply' : 'sum')
        setValue(event.target.value === 'cast' ? 'text' : event.target.value === 'sort' ? 'asc' : '')
      }}>{Object.entries(actions).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label>Nome do resultado<input value={name} onChange={event => setName(event.target.value)}/></label>
      {!['deduplicate','union'].includes(action) && <label>Coluna<select value={column} onChange={event => setColumn(event.target.value)}>{dataset.schema.map(item => <option key={item.name}>{item.name}</option>)}</select></label>}
      {needsValue && <label>{['calculate','aggregate','rename'].includes(action) ? 'Nome da coluna de saída' : 'Valor'}
        {action === 'cast' ? <select value={value} onChange={event => setValue(event.target.value)}>{['text','integer','decimal','date','boolean'].map(item => <option key={item}>{item}</option>)}</select> :
          action === 'sort' ? <select value={value} onChange={event => setValue(event.target.value)}><option value="asc">Crescente</option><option value="desc">Decrescente</option></select> :
          <input value={value} onChange={event => setValue(event.target.value)}/>}</label>}
      {['join','union'].includes(action) && <label>Segunda tabela<select value={relatedID} onChange={event => {setRelated(event.target.value);setOther(ctx.datasets.find(item=>item.id===event.target.value)?.schema[0]?.name || '')}}><option value="">Selecione uma tabela</option>{ctx.datasets.filter(item=>item.id!==dataset.id).map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
      {action==='join' && related && <label>Chave na segunda tabela<select value={other} onChange={event=>setOther(event.target.value)}>{related.schema.map(item=><option key={item.name}>{item.name}</option>)}</select></label>}
      {['calculate','aggregate'].includes(action) && <><label>Segunda coluna<select value={other} onChange={event => setOther(event.target.value)}>{dataset.schema.map(item => <option key={item.name}>{item.name}</option>)}</select></label>
        <label>Operador<select value={operator} onChange={event => setOperator(event.target.value)}>{(action === 'calculate' ? ['add','subtract','multiply','divide'] : ['sum','mean','min','max','count']).map(item => <option key={item}>{item}</option>)}</select></label></>}
    </div><div className="inline-actions"><button className="button secondary" disabled={busy} onClick={() => void run(true)}>Pré-visualizar</button><button className="button primary" disabled={busy || !name.trim()} onClick={() => void run(false)}>Salvar derivação</button></div>
    <ErrorBox error={error}/>{preview && <><p>{number(preview.total)} registros no resultado</p><DataTable result={preview}/></>}</div>
  </Panel>
}

function CatalogEditor({ctx, dataset}: DatasetView) {
  const [description, setDescription] = useState(dataset.description)
  const [tags, setTags] = useState(dataset.tags.join(', '))
  const [error, setError] = useState<unknown>()
  const [saved, setSaved] = useState(false)
  async function save() {
    setError(undefined); setSaved(false)
    try {
      await api(datasetPath(ctx, dataset), 'PATCH', {description, tags: tags.split(',').map(tag => tag.trim()).filter(Boolean)})
      ctx.refresh(); setSaved(true)
    } catch (err) {setError(err)}
  }
  return <div className="panel-body stack"><div className="form-grid"><label>Descrição<input value={description} onChange={event => setDescription(event.target.value)} placeholder="Descreva o dataset"/></label><label>Tags<input value={tags} onChange={event => setTags(event.target.value)} placeholder="Tags separadas por vírgula"/></label></div><div className="inline-actions"><button className="button secondary" onClick={() => void save()}>Salvar catálogo</button>{saved && <span role="status">Catálogo atualizado.</span>}</div><ErrorBox error={error}/></div>
}

type RelationshipSpec = {child_id:string; child_column:string; parent_id:string; parent_column:string}
type RelationshipsResponse = {
  confirmed: (Artifact<RelationshipSpec & {non_null_rows:number; null_rows:number}> & {child_table:string; parent_table:string})[]
  suggestions: RelationshipSpec[]
}

function Relationships({ctx, dataset}: DatasetView) {
  const initialTarget = ctx.datasets.find(item=>item.id!==dataset.id)
  const [targetID,setTarget] = useState(initialTarget?.id || '')
  const [childColumn,setChildColumn] = useState(dataset.schema[0]?.name || '')
  const [parentColumn,setParentColumn] = useState(initialTarget?.schema[0]?.name || '')
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState<unknown>()
  const target = ctx.datasets.find(item=>item.id===targetID)
  const names = new Map(ctx.datasets.map(item=>[item.id,item.table_name]))
  const relationships = useQuery({queryKey:[ctx.base,'relationships',dataset.id],
    queryFn:()=>api<RelationshipsResponse>(datasetPath(ctx,dataset)+'/relationships?suggest=true')})
  const format = (spec:RelationshipSpec) => `${names.get(spec.child_id)}.${spec.child_column} → ${names.get(spec.parent_id)}.${spec.parent_column}`
  async function approve(spec:RelationshipSpec) {
    setError(undefined);setBusy(true)
    try {await api(ctx.base+'/relationships','POST',spec);await relationships.refetch()}
    catch(failure){setError(failure)} finally {setBusy(false)}
  }
  async function revoke(id:string) {
    try {await api(ctx.base+'/relationships/'+id,'DELETE');await relationships.refetch()}
    catch(failure){setError(failure)}
  }
  return <div className="panel-body stack">
    <ErrorBox error={error || relationships.error}/>
    <form className="stack" onSubmit={event=>{event.preventDefault();void approve({child_id:dataset.id,child_column:childColumn,parent_id:targetID,parent_column:parentColumn})}}>
      <div className="form-grid">
        <label>Coluna de origem<select value={childColumn} onChange={event=>setChildColumn(event.target.value)}>{dataset.schema.map(col=><option key={col.name}>{col.name}</option>)}</select></label>
        <label>Dataset de destino<select value={targetID} onChange={event=>{
          setTarget(event.target.value)
          setParentColumn(ctx.datasets.find(item=>item.id===event.target.value)?.schema[0]?.name || '')
        }}><option value="">Selecione</option>{ctx.datasets.filter(item=>item.id!==dataset.id).map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        {target && <label>Chave única de destino<select value={parentColumn} onChange={event=>setParentColumn(event.target.value)}>{target.schema.map(col=><option key={col.name}>{col.name}</option>)}</select></label>}
      </div>
      <div><button className="button secondary" disabled={busy || !target}>Verificar e confirmar relacionamento</button></div>
    </form>
    {relationships.data?.confirmed.map(item=><div className="inline-actions" key={item.id}>
      <span className="mono">{format(item.data)}</span>
      <span className="tag tag-green">{number(item.data.non_null_rows)} referências verificadas</span>
      {!!item.data.null_rows && <small>{number(item.data.null_rows)} ausentes</small>}
      <button className="text-button" onClick={()=>void revoke(item.id)}>Remover confirmação</button>
    </div>)}
    {!!relationships.data?.suggestions.length && <><h3>Sugestões por nome e tipo</h3>
      {relationships.data.suggestions.map(item=><div className="inline-actions" key={format(item)}>
        <span className="mono">{format(item)}</span>
        <button className="text-button" disabled={busy} onClick={()=>void approve(item)}>Verificar</button>
      </div>)}</>}
  </div>
}

function OriginalFiles({ctx, dataset}: DatasetView) {
  const path = datasetPath(ctx, dataset) + '/originals'
  const originalFiles = useQuery({queryKey: [ctx.base, 'originals', dataset.id], queryFn: () => api<Original[]>(path)})
  const [error, setError] = useState<unknown>()
  async function remove(original: Original) {
    if (!window.confirm(`Excluir o arquivo original "${original.filename}"?`)) return
    try {
      await api(path + '/' + original.id, 'DELETE')
      void originalFiles.refetch()
    } catch (failure) {setError(failure)}
  }
  return <div className="panel-body stack"><ErrorBox error={error || originalFiles.error}/>
    {originalFiles.isLoading ? <Busy/> : !originalFiles.data?.length ?
      <Empty title="Nenhum original armazenado" text="Ative a opção de conservar o arquivo durante a importação."/> :
      originalFiles.data.map(file => <div key={file.id} className="inline-actions">
        <a href={'/api'+path+'/'+file.id} className="button secondary"><Download size={15}/>{file.filename}</a>
        <small>{storageSize(file.bytes)} · SHA-256 <span className="mono">{file.hash.slice(0, 16)}</span></small>
        <button className="icon-button" onClick={()=>void remove(file)} aria-label={'Excluir original '+file.filename}><Trash2 size={15}/></button>
      </div>)}
  </div>
}

export function DataPage({ctx}: {ctx: PageContext}) {
  const [search, setSearch] = useState('')
  const [dialog, setDialog] = useState(ctx.importOpen)
  const [run, setRun] = useState('')
  const jobs = useQuery({queryKey: [ctx.base, 'import-history'], queryFn: () => api<ImportJob[]>(ctx.base + '/imports'),
    refetchInterval: query => query.state.data?.some(job => !importFinished(job.stage)) ? 800 : false})
  const [tab, setTab] = useState('schema')
  const [error, setError] = useState<unknown>()
  const dataset = ctx.dataset
  const filtered = ctx.datasets.filter(item => [item.name,item.table_name,item.description,...item.tags,...item.schema.map(col=>col.name)].some(value => value.toLowerCase().includes(search.toLowerCase())))
  const manifest = useQuery({queryKey: [ctx.base, 'manifest'], queryFn: () => api<Artifact<{relationships:string[][]}>[]>(ctx.base + '/artifacts/manifest')})
  const preview = useQuery({queryKey: [ctx.base, 'catalog-preview', dataset?.id], queryFn: () => api<Result>(datasetPath(ctx, dataset!) + '/preview?limit=8'), enabled: !!dataset && tab === 'sample'})
  async function remove() {
    if (!dataset || !window.confirm(`Excluir "${dataset.name}" do workspace?`)) return
    try {await api(datasetPath(ctx, dataset), 'DELETE'); ctx.refresh()} catch (err) {setError(err)}
  }
  return <>
    <Intro icon={Database} title="Meus dados" text="Importe arquivos, organize o catálogo e revise as versões dos seus datasets." actions={<button className="button primary" onClick={() => setDialog(true)}><Upload size={16}/> Importar dados</button>}/>
    <ErrorBox error={error}/>
    <Panel title="Catálogo de dados" detail={`${ctx.datasets.length} tabelas no workspace`} actions={<label className="field-search"><Search size={16}/><input placeholder="Buscar datasets…" aria-label="Buscar datasets" value={search} onChange={event => setSearch(event.target.value)}/></label>}>
      {filtered.length ? <div className="table-wrap"><table><thead><tr><th>Dataset</th><th>Origem</th><th>Linhas</th><th>Colunas</th><th>Tamanho</th><th>Importação</th><th>Versão</th></tr></thead><tbody>
        {filtered.map(item => <tr className={item.id === dataset?.id ? 'selected-row' : ''} key={item.id}><td><button className="table-link" onClick={() => ctx.select(item.id)}><Database size={15}/>{item.name}</button></td><td><DatasetBadge synthetic={item.synthetic}/></td><td>{number(item.rows)}</td><td>{item.schema.length}</td><td>{storageSize(item.bytes)}</td><td>{shortDate(item.created_at)}</td><td>v{item.version}</td></tr>)}
      </tbody></table></div> : <Empty title="Nenhum dataset encontrado" text="Importe um arquivo ou ajuste a busca."/>}
    </Panel>
    {dataset && <Panel title={dataset.name} detail={dataset.table_name} actions={<div className="inline-actions"><button className="button secondary" onClick={() => ctx.navigate('explorar')}><Table2 size={15}/> Explorar</button>{dataset.source !== 'demo' && <button className="icon-button" aria-label="Excluir dataset" onClick={() => void remove()}><Trash2 size={17}/></button>}</div>}>
      <div className="tabs">{[['schema','Esquema'],['sample','Pré-visualização'],['lineage','Linhagem'],['relationships','Relacionamentos'],['originals','Originais'],['transform','Transformar']].map(([key,label]) => <button key={key} className={key === tab ? 'selected' : ''} onClick={() => setTab(key)}>{label}</button>)}</div>
      {tab === 'schema' && <><div className="table-wrap"><table><thead><tr><th>Coluna</th><th>Tipo físico</th><th>Papel sugerido</th></tr></thead><tbody>{dataset.schema.map(col => <tr key={col.name}><td className="mono">{col.name}</td><td>{col.type}{col.potentially_sensitive && <> <span className="tag tag-amber">Possível dado sensível</span></>}</td><td>{({identifier:'Identificador', numeric:'Medida', temporal:'Temporal', categorical:'Categoria'} as Record<string,string>)[col.role]}</td></tr>)}</tbody></table></div><CatalogEditor key={dataset.id} ctx={ctx} dataset={dataset}/></>}
      {tab === 'sample' && (preview.isLoading ? <Busy/> : preview.data ? <DataTable result={preview.data}/> : <ErrorBox error={preview.error}/>)}
      {tab === 'lineage' && <div className="panel-body stack"><div className="info-box"><GitBranch size={17}/><span>{dataset.lineage ? `Versão ${dataset.version} derivada de ${ctx.datasets.find(item => item.id === dataset.lineage?.source_id)?.name || dataset.lineage.source_id} v${dataset.lineage.source_version}.` : 'Versão de origem. Nenhuma transformação aplicada.'}</span></div>
        {dataset.lineage && <pre>{JSON.stringify(dataset.lineage.operations, null, 2)}</pre>}
        {manifest.data?.[0]?.data.relationships.filter(link => link.some(side => side.startsWith(dataset.table_name + '.'))).map(([from,to]) => <div className="inline-actions mono" key={from}>{from}<ArrowRight size={15}/>{to}<span className="tag">Validado nos dados sintéticos</span></div>)}
        <small>SHA-256 · <span className="mono hash">{dataset.hash}</span></small></div>}
      {tab === 'relationships' && <Relationships key={dataset.id} ctx={ctx} dataset={dataset}/>}
      {tab === 'originals' && <OriginalFiles key={dataset.id} ctx={ctx} dataset={dataset}/>}
      {tab === 'transform' && <Transform key={dataset.id} ctx={ctx} dataset={dataset}/>}
    </Panel>}
    {!!jobs.data?.length && <Panel title="Importações">
      <div className="simple-list">{jobs.data.map(job => <button key={job.run_id} onClick={() => {setRun(job.run_id);setDialog(true)}}>
        <Upload size={15}/><span><b>{job.preview ? 'Pré-visualização' : 'Importação'} · {job.completed}/{job.total} arquivos</b>
        <small>{({completed:'Finalizada',cancelled:'Cancelada',failed:'Falhou'} as Record<string,string>)[job.stage] || 'Em processamento'} · {shortDate(job.updated_at)}</small></span><ChevronRight size={15}/>
      </button>)}</div>
    </Panel>}
    {dialog && <ImportDialog key={run} ctx={ctx} initialRun={run} close={() => {setDialog(false);setRun('');void jobs.refetch()}}/>}
  </>
}

export function Explorer({ctx}: {ctx: PageContext}) {
  const [offset, setOffset] = useState(0)
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('')
  const [desc, setDesc] = useState(false)
  const [visible, setVisible] = useState<string[]>()
  const [tab, setTab] = useState('table')
  const dataset = ctx.dataset
  const params = new URLSearchParams({limit:'30', offset:String(offset), search, sort, desc:String(desc)})
  const results = useQuery({queryKey: [ctx.base, 'preview', dataset?.id, String(params)], queryFn: () => api<Result>(datasetPath(ctx, dataset!) + '/preview?' + params), enabled: !!dataset})
  const statistics = useQuery({queryKey: [ctx.base, 'statistics', dataset?.id], queryFn: () => api<{correlations:{x:string;y:string;n:number;pearson:number}[]}>(datasetPath(ctx, dataset!) + '/statistics'), enabled: !!dataset && tab === 'statistics'})
  return <>
    <Intro icon={Table2} title="Explorar dados" text="Inspecione registros, compare variáveis e investigue padrões no dataset ativo." actions={dataset && <button className="button secondary" onClick={() => ctx.navigate('visualizacoes')}>Criar visualização <ArrowRight size={15}/></button>}/>
    {!dataset ? <Panel><Empty title="Selecione um dataset"><button className="button primary" onClick={ctx.openImport}>Importar dados</button></Empty></Panel> :
      <Panel title={dataset.name} detail={`${number(dataset.rows)} registros · v${dataset.version}`} actions={<DatasetBadge synthetic={dataset.synthetic}/>}>
        <div className="tabs"><button className={tab==='table'?'selected':''} onClick={() => setTab('table')}>Registros</button><button className={tab==='statistics'?'selected':''} onClick={() => setTab('statistics')}>Estatísticas</button></div>
        {tab === 'table' ? <>
          <div className="data-toolbar"><label className="field-search"><Search size={16}/><input aria-label="Filtrar registros" placeholder="Filtrar registros…" value={search} onChange={event => {setSearch(event.target.value); setOffset(0)}}/></label>
          <details className="column-picker"><summary className="button secondary"><Filter size={14}/> Colunas</summary><div>{dataset.schema.map(col => <label className="checkbox" key={col.name}><input type="checkbox" checked={!visible || visible.includes(col.name)} onChange={event => setVisible(event.target.checked ? [...(visible || []), col.name] : (visible || dataset.schema.map(item => item.name)).filter(name => name !== col.name))}/>{col.name}</label>)}</div></details></div>
          <ErrorBox error={results.error}/>{results.isLoading ? <Busy/> : results.data && <DataTable result={results.data} sort={sort} desc={desc} visible={visible} onSort={col => {if(results.data?.masked_columns?.includes(col))return;setDesc(sort === col ? !desc : false); setSort(col); setOffset(0)}}/>}
          <div className="pagination"><button className="button secondary" aria-label="Página anterior" disabled={!offset} onClick={() => setOffset(Math.max(0,offset-30))}><ArrowLeft size={15}/></button><span>Página {Math.floor(offset/30)+1}</span><button className="button secondary" aria-label="Próxima página" disabled={!results.data?.has_more} onClick={() => setOffset(offset+30)}><ArrowRight size={15}/></button></div>
        </> : <div className="panel-body stack">{ctx.profile?.overview.series.length ? <Chart data={ctx.profile.overview.series.map(item=>({label:item.period,value:item.value}))} type="line" valueLabel={ctx.profile.overview.metric || 'Registros'}/> : null}
          <h3>Correlações de Pearson</h3><ErrorBox error={statistics.error}/>{statistics.isLoading ? <Busy/> : statistics.data?.correlations.length ? <DataTable result={{columns:['Coluna X','Coluna Y','Observações','Pearson r'],rows:statistics.data.correlations.map(item=>[item.x,item.y,item.n,item.pearson])}}/> : <Empty title="Sem pares numéricos comparáveis"/>}
        </div>}
      </Panel>}
    {dataset && tab === 'statistics' && <Inspections ctx={ctx}/>}
  </>
}

type Rule = Artifact<{rule:string;column:string}> & {violations: number | null; evaluated: number; status: string}
const ruleNames: Record<string,string> = {not_null:'Preenchimento',unique:'Unicidade',range:'Intervalo',allowed_values:'Valores permitidos',pattern:'Padrão textual'}
export function Quality({ctx}: {ctx: PageContext}) {
  const [column, setColumn] = useState(ctx.dataset?.schema[0]?.name || '')
  const [rule, setRule] = useState('not_null')
  const [pattern,setPattern] = useState('')
  const [values,setValues] = useState('')
  const [min, setMin] = useState('0')
  const [max, setMax] = useState('100')
  const [selected, setSelected] = useState('')
  const [error, setError] = useState<unknown>()
  const dataset = ctx.dataset
  const profile = ctx.profile?.profile
  const rules = useQuery({queryKey: [ctx.base, 'quality', dataset?.id], queryFn: () => api<Rule[]>(datasetPath(ctx, dataset!) + '/quality'), enabled: !!dataset})
  async function create(event: FormEvent) {
    event.preventDefault(); setError(undefined)
    try {
      await api(ctx.base + '/artifacts/rule','POST',{title: `${column} · ${ruleNames[rule]}`, data:{dataset_id:dataset?.id, column, rule, min:Number(min), max:Number(max), pattern, values:values.split('\n').map(item=>item.trim()).filter(Boolean)}})
      void rules.refetch()
    } catch (err) {setError(err)}
  }
  const info = profile?.columns.find(item => item.name === selected)
  return <>
    <Intro icon={ShieldCheck} title="Qualidade & perfil" text="Meça completude, unicidade e violações de regras no dataset ativo."/>
    {!dataset ? <Panel><Empty title="Nenhum dataset ativo"/></Panel> : !profile ? <Busy/> : <>
      <div className="metrics-grid">
        <Metric icon={ShieldCheck} title="Completude" value={number(profile.completeness,2)+'%'} hint="Células preenchidas" tone="green"/>
        <Metric icon={Layers3} title="Unicidade" value={number(profile.unique_rows,2)+'%'} hint="Linhas distintas"/>
        <Metric icon={Filter} title="Ausências" value={number(profile.missing)} hint="Células sem valor" tone="blue"/>
        <Metric icon={Files} title="Duplicidades" value={number(profile.duplicates)} hint="Linhas repetidas" tone="amber"/>
      </div>
      <Panel title="Perfil por coluna" detail={dataset.name}>
        <div className="table-wrap"><table><thead><tr><th>Coluna</th><th>Tipo</th><th>Ausentes</th><th>Distintos</th><th>Completude</th><th>Anomalias IQR</th></tr></thead><tbody>{profile.columns.map(item => <tr key={item.name} className={item.name===selected?'selected-row':''}>
          <td><button className="table-link" onClick={() => setSelected(item.name)}>{item.name}</button></td><td>{item.type}</td><td>{item.missing}</td><td>{number(item.unique)}</td><td>{number(item.completeness,2)}%</td><td>{String(item.stats?.outliers ?? '—')}</td>
        </tr>)}</tbody></table></div>
        {info && <div className="panel-body stack"><h3>{info.name}</h3>{info.histogram && <Chart data={info.histogram.map(item=>({label:item.bin,value:item.count}))} type="bar" valueLabel="Frequência"/>}
          {info.stats && <div className="tag-row">{Object.entries(info.stats).map(([key,value])=><span className="tag" key={key}>{key} · {typeof value==='number'?number(value,2):String(value ?? '—')}</span>)}</div>}</div>}
      </Panel>
      <Panel title="Regras de qualidade" actions={<button className="button secondary" onClick={() => void rules.refetch()}>Reexecutar</button>}>
        <form className="panel-body stack" onSubmit={create}><div className="form-grid">
          <label>Coluna<select value={column} onChange={event => setColumn(event.target.value)}>{dataset.schema.map(col => <option key={col.name}>{col.name}</option>)}</select></label>
          <label>Regra<select value={rule} onChange={event => setRule(event.target.value)}><option value="not_null">Não nulo</option><option value="unique">Único</option><option value="range">Intervalo</option><option value="allowed_values">Valores permitidos</option><option value="pattern">Padrão textual</option></select></label>
          {rule === 'range' && <><label>Mínimo<input type="number" value={min} onChange={event=>setMin(event.target.value)}/></label><label>Máximo<input type="number" value={max} onChange={event=>setMax(event.target.value)}/></label></>}
          {rule === 'allowed_values' && <label>Valores, um por linha<textarea value={values} onChange={event=>setValues(event.target.value)}/></label>}
          {rule === 'pattern' && <label>Expressão regular<input value={pattern} maxLength={200} onChange={event=>setPattern(event.target.value)}/></label>}
        </div><div><button className="button primary"><Plus size={15}/> Adicionar regra</button></div><ErrorBox error={error || rules.error}/></form>
        {rules.data?.length ? <DataTable result={{columns:['Regra','Verificados','Violações','Estado'], rows:rules.data.map(item=>[item.title,item.evaluated,item.violations,({pass:'Aprovada',fail:'Com violações',not_applicable:'Não aplicável'} as Record<string,string>)[item.status]])}}/> : <Empty title="Nenhuma regra cadastrada"/>}
      </Panel>
    </>}
  </>
}

export function Connections({ctx}: {ctx: PageContext}) {
  const health = useQuery({queryKey:['health'],queryFn:()=>api<{status:string;engine:string}>('/health')})
  return <>
    <Intro icon={HardDrive} title="Conexões" text="Gerencie as fontes de dados disponíveis no ambiente local."/>
    <div className="source-grid"><Panel title="Arquivos locais" detail="Importação para Parquet"><div className="panel-body stack"><span className="section-icon"><Upload size={20}/></span><p>Adicione CSV, TSV, Excel, JSON ou Parquet ao workspace.</p><div><button className="button primary" onClick={ctx.openImport}>Importar arquivo</button></div></div></Panel>
      <Panel title="Datasets demonstrativos" detail="Dados sintéticos reproduzíveis"><div className="panel-body stack"><span className="section-icon"><FlaskConical size={20}/></span><p>{number(ctx.datasets.filter(item=>item.source==='demo').length)} tabelas de demonstração neste workspace.</p><div><button className="button secondary" onClick={() => ctx.navigate('dados')}>Abrir catálogo <ChevronRight size={15}/></button></div></div></Panel>
      <Panel title="DuckDB local" detail="Motor de consultas"><div className="panel-body stack"><span className="section-icon"><Database size={20}/></span><p>{health.data?.status === 'ok' ? 'API disponível para consultas do workspace.' : 'Consultando disponibilidade da API.'}</p><ErrorBox error={health.error}/><div><button className="button secondary" onClick={() => ctx.navigate('sql')}>Abrir SQL Studio <ChevronRight size={15}/></button></div></div></Panel></div>
  </>
}

export function PreferencesPage({ctx, changeWorkspace}: {ctx:PageContext; changeWorkspace:(id:string)=>void}) {
  const [name,setName]=useState(ctx.workspace.name)
  const [description,setDescription]=useState(ctx.workspace.description)
  const [numberFormat,setNumberFormat]=useState(ctx.workspace.preferences.number_format || 'pt-BR')
  const [dateFormat,setDateFormat]=useState(ctx.workspace.preferences.date_format || 'pt-BR')
  const [color,setColor]=useState(ctx.workspace.preferences.chart_color || '#8b6cf6')
  const [cache,setCache]=useState(ctx.workspace.preferences.ai_cache ?? true)
  const [mask,setMask]=useState(ctx.workspace.preferences.mask_previews ?? false)
  const [restricted,setRestricted]=useState(ctx.workspace.preferences.restricted_columns?.join(', ') || '')
  const [newName,setNewName]=useState('')
  const [message,setMessage]=useState('')
  const [error,setError]=useState<unknown>()
  async function save(event:FormEvent) {
    event.preventDefault();setError(undefined);setMessage('')
    try {
      await api(ctx.base,'PUT',{name,description})
      await api(ctx.base+'/preferences','PUT',{number_format:numberFormat,date_format:dateFormat,chart_color:color,ai_cache:cache,mask_previews:mask,restricted_columns:restricted.split(',').map(x=>x.trim()).filter(Boolean)})
      setMessage('Preferências salvas.');ctx.refresh()
    } catch(err){setError(err)}
  }
  async function create(event:FormEvent) {
    event.preventDefault();setError(undefined)
    try {const workspace=await api<Workspace>('/workspaces','POST',{name:newName});await ctx.refresh();changeWorkspace(workspace.id)} catch(err){setError(err)}
  }
  async function remove() {
    if (!window.confirm(`Excluir o workspace "${name}" e seus dados?`)) return
    try {await api(ctx.base,'DELETE');ctx.refresh();changeWorkspace('demo')} catch(err){setError(err)}
  }
  return <>
    <Intro icon={Settings2} title="Preferências" text="Ajuste as configurações do workspace, a privacidade e os formatos."/>
    <ErrorBox error={error}/>
    <Panel title="Configurações do workspace"><form className="panel-body stack" onSubmit={save}><div className="form-grid">
      <label>Nome<input required value={name} onChange={event=>setName(event.target.value)}/></label><label>Descrição<input value={description} onChange={event=>setDescription(event.target.value)}/></label>
      <label>Formato numérico<select value={numberFormat} onChange={event=>setNumberFormat(event.target.value)}><option>pt-BR</option><option>en-US</option></select></label>
      <label>Formato de data<select value={dateFormat} onChange={event=>setDateFormat(event.target.value)}><option>pt-BR</option><option>ISO</option></select></label>
      <label>Cor padrão dos gráficos<input type="color" value={color} onChange={event=>setColor(event.target.value)}/></label>
      <label>Colunas restritas<input placeholder="ex.: email, customer_id" value={restricted} onChange={event=>setRestricted(event.target.value)}/></label>
    </div><label className="checkbox"><input type="checkbox" checked={cache} onChange={event=>setCache(event.target.checked)}/> Reutilizar planos de IA no workspace</label><label className="checkbox"><input type="checkbox" checked={mask} onChange={event=>setMask(event.target.checked)}/> Ocultar colunas sensíveis e restritas nas prévias e no explorador</label><div className="inline-actions"><button className="button primary">Salvar preferências</button>{message && <span role="status">{message}</span>}</div></form></Panel>
    <Panel title="Workspaces"><form className="panel-body inline-actions" onSubmit={create}><label className="grow">Novo workspace<input required value={newName} onChange={event=>setNewName(event.target.value)} placeholder="Nome do workspace"/></label><button className="button secondary"><Plus size={16}/> Criar</button></form>
      {ctx.workspace.id !== 'demo' && <div className="panel-body"><button className="button danger" onClick={()=>void remove()}><Trash2 size={15}/> Excluir workspace atual</button></div>}</Panel>
  </>
}
