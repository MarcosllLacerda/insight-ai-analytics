import { useQuery } from '@tanstack/react-query'
import Editor, { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/esm/vs/editor/editor.api.js'
import type { editor as MonacoEditor, IPosition } from 'monaco-editor'
import 'monaco-editor/esm/vs/basic-languages/sql/sql.contribution'
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import { ArrowLeft, ArrowRight, Bookmark, ChevronDown, Clock3, CodeXml, Database, Download, Play, Plus, Square, Table2, WandSparkles, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, csv, number, tableSQL, type Artifact, type Result } from './api'
import type { PageContext } from './main'
import { Busy, DataTable, Empty, ErrorBox, Intro, Panel } from './ui'

loader.config({monaco})
self.MonacoEnvironment = { getWorker: () => new EditorWorker() }

type EditorTab = {id:string; name:string; text:string}
const examples = {
  retail_sales: 'SELECT category, COUNT(*) AS registros, ROUND(SUM(revenue), 2) AS receita\nFROM retail_sales\nGROUP BY category\nORDER BY receita DESC',
  operations: 'SELECT unit, ROUND(AVG(duration_minutes), 2) AS tempo_medio\nFROM operations\nGROUP BY unit\nORDER BY tempo_medio DESC',
  orders: 'WITH totals AS (\n  SELECT order_id, SUM(quantity * unit_price) AS total\n  FROM order_items GROUP BY order_id\n)\nSELECT o.order_id, c.customer, t.total, RANK() OVER (ORDER BY t.total DESC) AS ranking\nFROM orders o\nJOIN customers c USING (customer_id)\nJOIN totals t ON t.order_id = o.order_id\nORDER BY ranking',
}
function formatSQL(text: string) {
  const tokens = text.match(/'(?:''|[^'])*'|"(?:""|[^"])*"|--[^\n]*|\/\*[\s\S]*?\*\/|\b(?:SELECT|FROM|GROUP\s+BY|ORDER\s+BY|WHERE|HAVING|LIMIT|LEFT\s+JOIN|INNER\s+JOIN|JOIN|WITH|UNION\s+ALL)\b|./gis)
  return (tokens || []).map((token, i)=>/^(SELECT|FROM|GROUP\s+BY|ORDER\s+BY|WHERE|HAVING|LIMIT|LEFT\s+JOIN|INNER\s+JOIN|JOIN|WITH|UNION\s+ALL)$/i.test(token) ? (i ? '\n' : '')+token.toUpperCase() : token).join('').replace(/ +\n/g,'\n').replace(/\n{2,}/g,'\n').trim()
}
export default function Studio({ctx}: {ctx:PageContext}) {
  const initial = ctx.sqlDraft || examples[ctx.dataset?.table_name as keyof typeof examples] || tableSQL(ctx.dataset)
  const [tabs,setTabs]=useState<EditorTab[]>([{id:'initial',name:'Consulta 1',text:initial}])
  const [active,setActive]=useState('initial')
  const [result,setResult]=useState<Result>()
  const [useCache,setUseCache]=useState(false)
  const [running,setRunning]=useState('')
  const [error,setError]=useState<unknown>()
  const [savedName,setSavedName]=useState('')
  const [notice,setNotice]=useState('')
  const [side,setSide]=useState<'history'|'saved'>('history')
  const [opened,setOpened]=useState(ctx.dataset?.id)
  const activeTab=tabs.find(item=>item.id===active) || tabs[0]
  const saved=useQuery({queryKey:[ctx.base,'query'],queryFn:()=>api<Artifact<{sql:string}>[]>(ctx.base+'/artifacts/query')})
  const change=(value:string)=>setTabs(items=>items.map(item=>item.id===activeTab.id?{...item,text:value}:item))
  const commands=useRef<{dispose:()=>void}[]>([])
  const runRef=useRef<()=>void>(()=>{})
  const catalogRef=useRef(ctx.datasets)
  catalogRef.current=ctx.datasets
  useEffect(()=>()=>commands.current.forEach(item=>item.dispose()),[])
  function add(value?:string) {
    const id=crypto.randomUUID()
    setTabs(items=>[...items,{id,name:`Consulta ${items.length + 1}`,text:value || tableSQL(ctx.dataset)}]);setActive(id)
  }
  async function run(offset=0, query=activeTab.text) {
    if(running || !query.trim()) return
    setError(undefined);setNotice('')
    const id=crypto.randomUUID()
    setRunning(id)
    try {const output=await api<Result>(ctx.base+'/sql','POST',{sql:query,id,limit:50,offset,use_cache:useCache});setResult(output)}
    catch(err){setError(err);setResult(undefined)}
    finally{setRunning('');ctx.refresh()}
  }
  runRef.current=()=>void run()
  async function cancel() {
    try {
      const response=await api<{cancelled:boolean}>(ctx.base+'/sql/'+running+'/cancel','POST')
      if (!response.cancelled) setNotice('A consulta já terminou ou ainda está iniciando.')
    } catch(err){setError(err)}
  }
  async function save() {
    setError(undefined);setNotice('')
    try {await api(ctx.base+'/artifacts/query','POST',{title:savedName.trim() || activeTab.name,data:{sql:activeTab.text}});setSavedName('');setNotice('Consulta salva.');void saved.refetch();setSide('saved')}
    catch(err){setError(err)}
  }
  const demoSQL=examples[ctx.dataset?.table_name as keyof typeof examples] || tableSQL(ctx.dataset)
  return <>
    <Intro icon={CodeXml} title="SQL Studio" text="Escreva consultas DuckDB, inspecione o esquema e exporte resultados."/>
    <div className="studio-grid">
      <Panel title="Catálogo" className="studio-catalog"><div className="catalog-tree">{ctx.datasets.map(item=><div key={item.id}>
        <button className={opened===item.id?'tree-active':''} onClick={()=>setOpened(opened===item.id?undefined:item.id)}><Database size={15}/><span>{item.table_name}</span><ChevronDown size={13}/></button>
        {opened===item.id&&<ul>{item.schema.map(col=><li key={col.name}><span>{col.name}</span><small>{col.type}</small></li>)}</ul>}
      </div>)}</div></Panel>
      <Panel className="studio-editor">
        <div className="editor-tabs">{tabs.map(item=><div className={item.id===active?'editor-tab current':'editor-tab'} key={item.id}><button onClick={()=>setActive(item.id)}>{item.name}</button>{tabs.length>1&&<button className="close-tab" aria-label={'Fechar '+item.name} onClick={()=>{setTabs(tabs.filter(tab=>tab.id!==item.id));if(active===item.id)setActive(tabs.find(tab=>tab.id!==item.id)!.id)}}><X size={13}/></button>}</div>)}<button className="icon-button" aria-label="Nova aba SQL" onClick={()=>add()}><Plus size={17}/></button></div>
        <Editor height="286px" language="sql" theme="insight-dark" path={activeTab.id} value={activeTab.text} onChange={value=>change(value||'')} loading={<Busy/>}
          beforeMount={instance=>instance.editor.defineTheme('insight-dark',{base:'vs-dark',inherit:true,rules:[{token:'keyword',foreground:'BC9CFF'}],colors:{'editor.background':'#0e1628','editorLineNumber.foreground':'#677692','editor.lineHighlightBackground':'#18223a'}})}
          onMount={(editor,instance)=>{
            commands.current.forEach(item=>item.dispose())
            commands.current=[instance.languages.registerCompletionItemProvider('sql',{provideCompletionItems:(_model: MonacoEditor.ITextModel, position: IPosition)=>{
              const suggestions=catalogRef.current.flatMap(item=>[{label:item.table_name,kind:instance.languages.CompletionItemKind.Struct,insertText:item.table_name},...item.schema.map(col=>({label:col.name,kind:instance.languages.CompletionItemKind.Field,insertText:col.name}))])
              return {suggestions:suggestions.map(item=>({...item,range:{startLineNumber:position.lineNumber,endLineNumber:position.lineNumber,startColumn:position.column,endColumn:position.column}}))}
            }})]
            editor.addCommand(instance.KeyMod.CtrlCmd | instance.KeyCode.Enter,()=>runRef.current())
          }}
          options={{minimap:{enabled:false},padding:{top:16},fontSize:14,scrollBeyondLastLine:false,wordWrap:'on',automaticLayout:true,accessibilitySupport:'on',ariaLabel:'Editor SQL'}}/>
        <div className="editor-controls"><div className="inline-actions"><button className="button primary" disabled={!!running} onClick={()=>void run()}><Play size={15}/>{running?'Executando…':'Executar consulta'}</button>{running&&<button className="button secondary" onClick={()=>void cancel()}><Square size={14}/> Cancelar</button>}
          <button className="button secondary" onClick={()=>change(formatSQL(activeTab.text))}><WandSparkles size={14}/> Formatar</button><button className="button secondary" onClick={()=>add(demoSQL)}>Consulta de exemplo</button></div><kbd>Ctrl Enter</kbd></div><div className="panel-body"><label className="checkbox"><input type="checkbox" checked={useCache} onChange={event=>setUseCache(event.target.checked)}/> Reutilizar resultados elegíveis por até cinco minutos</label></div>
      </Panel>
      <Panel title="Consultas" className="studio-history"><div className="tabs"><button className={side==='history'?'selected':''} onClick={()=>setSide('history')}>Histórico</button><button className={side==='saved'?'selected':''} onClick={()=>setSide('saved')}>Salvas</button></div>
        <div className="simple-list">{(side==='history'?ctx.history.map(item=>({id:item.id,title:item.sql,sql:item.sql,detail:`${item.status === 'ok' ? item.duration_ms+' ms' : 'Falhou'} · ${item.origin}`})):(saved.data||[]).map(item=>({id:item.id,title:item.title,sql:item.data.sql,detail:item.source_status==='stale'?'Fonte alterada ou removida':'Consulta salva'}))).slice(0,8).map(item=><button key={item.id} onClick={()=>add(item.sql)}><Clock3 size={14}/><span><b>{item.title}</b><small>{item.detail}</small></span></button>)}</div>
        {!(side==='history'?ctx.history.length:saved.data?.length)&&<Empty title="Nenhuma consulta"/>}
        <div className="save-query"><input aria-label="Nome da consulta" placeholder="Nome da consulta" value={savedName} maxLength={100} onChange={event=>setSavedName(event.target.value)}/><button className="button secondary" onClick={()=>void save()}><Bookmark size={14}/> Salvar</button></div>
      </Panel>
    </div>
    <Panel title="Resultados" detail={result?`${number(result.returned_rows)} retornados · ${number(result.duration_ms)} ms${result.evidence?.cache_hit?' · cache':''}`:'A saída da consulta aparece aqui.'} actions={result&&<button className="button secondary" onClick={()=>csv(result)}><Download size={15}/> Exportar CSV</button>}>
      <ErrorBox error={error}/>{notice&&<p role="status" className="panel-body">{notice}</p>}
      {result?<><DataTable result={result}/><div className="pagination"><button className="button secondary" aria-label="Página anterior" disabled={!result.offset||!!running} onClick={()=>void run((result.offset||0)-50,result.sql)}><ArrowLeft size={15}/></button>
        <span>Página {Math.floor((result.offset||0)/50)+1}</span><button className="button secondary" aria-label="Próxima página" disabled={!result.has_more||!!running} onClick={()=>void run((result.offset||0)+50,result.sql)}><ArrowRight size={15}/></button></div></> : running?<Busy/>:!error&&<div className="muted-pane"><Table2 size={20}/> Execute uma consulta para ver as linhas retornadas.</div>}
    </Panel>
  </>
}
