import { Activity, ArrowDownToLine, PanelLeftClose, ArrowRight, Bell, Blocks, BookOpen, ChartNoAxesCombined, ChevronDown, ChevronRight, CircleHelp, CodeXml, Cpu, Database, FileText, FlaskConical, House, Layers3, Menu, Plug, Search, Settings2, ShieldCheck, Sparkles, Table2, X } from 'lucide-react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useState } from 'react'
import { api, type AIStatus, type Dataset, type History, type Profile, type Workspace } from './api'
import { Busy, ErrorBox } from './ui'
import { Home } from './home'
import { DataPage, Explorer, Quality, Connections, PreferencesPage } from './data'
import { Assistant, Charts, Reports, Models } from './workbench'
import './style.css'

const Studio = lazy(() => import('./studio'))
const navigation = [
  { section: 'WORKSPACE', links: [
    { key: 'inicio', title: 'Visão geral', icon: House },
    { key: 'dados', title: 'Meus dados', icon: Database },
    { key: 'explorar', title: 'Explorar dados', icon: Table2 },
    { key: 'qualidade', title: 'Qualidade & perfil', icon: ShieldCheck },
  ]},
  { section: 'ANÁLISE', links: [
    { key: 'sql', title: 'SQL Studio', icon: CodeXml },
    { key: 'ia', title: 'IA Analítica', icon: Sparkles },
    { key: 'visualizacoes', title: 'Visualizações', icon: ChartNoAxesCombined },
    { key: 'relatorios', title: 'Relatórios', icon: FileText },
  ]},
  { section: 'CONFIGURAÇÃO', links: [
    { key: 'conexoes', title: 'Conexões', icon: Plug },
    { key: 'modelos', title: 'Modelos de IA', icon: Cpu },
    { key: 'preferencias', title: 'Preferências', icon: Settings2 },
  ]},
]
const routes = navigation.flatMap(group => group.links)
const currentPage = () => routes.find(link => link.key === location.hash.slice(1))?.key || 'inicio'
export type PageContext = {
  base: string; dataset?: Dataset; datasets: Dataset[]; workspace: Workspace; profile?: Profile; profileLoading: boolean
  status?: AIStatus; history: History[]; navigate: (key: string) => void; select: (id: string) => void
  refresh: () => Promise<void>; openSQL: (value: string) => void; sqlDraft: string; importOpen: boolean; openImport: () => void
}
const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 15_000 } } })

function App() {
  const queryClient = useQueryClient()
  const [route, setRoute] = useState(currentPage)
  const [workspaceID, setWorkspace] = useState(() => localStorage.getItem('insight-workspace') || 'demo')
  const [datasetID, setDataset] = useState(() => localStorage.getItem('insight-dataset') || '')
  const [sqlDraft, setDraft] = useState('')
  const [importOpen, setImportOpen] = useState(false)
  const [slim, setSlim] = useState(false)
  const [mobile, setMobile] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [helpOpen, setHelpOpen] = useState(false)
  const [search, setSearch] = useState('')
  const base = '/workspaces/' + workspaceID
  const workspaces = useQuery({queryKey: ['workspaces'], queryFn: () => api<Workspace[]>('/workspaces')})
  const workspace = workspaces.data?.find(item => item.id === workspaceID)
  const list = useQuery({queryKey: [base, 'datasets'], queryFn: () => api<Dataset[]>(base + '/datasets'), enabled: !!workspace})
  const datasets = list.data || []
  const dataset = datasets.find(item => item.id === datasetID) || datasets[0]
  const profile = useQuery({queryKey: [base, 'profile', dataset?.id], queryFn: () => api<Profile>(base + '/datasets/' + dataset?.id + '/profile'), enabled: !!dataset})
  const status = useQuery({queryKey: [base, 'status'], queryFn: () => api<AIStatus>(base + '/ai/status'), enabled: !!workspace})
  const history = useQuery({queryKey: [base, 'history'], queryFn: () => api<History[]>(base + '/history'), enabled: !!workspace})
  const page = routes.find(link => link.key === route) || routes[0]
  const workspaceChanged = (id: string) => { setWorkspace(id); localStorage.setItem('insight-workspace', id); setDraft('') }
  const select = (id: string) => {setDataset(id); localStorage.setItem('insight-dataset', id)}
  const navigate = (key: string) => {location.hash = key; setRoute(key); setMobile(false); window.scrollTo(0, 0)}
  const openSQL = (value: string) => {setDraft(value); navigate('sql')}
  const openImport = () => {setImportOpen(true); navigate('dados')}
  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({queryKey: [base]}),
      queryClient.invalidateQueries({queryKey: ['workspaces']}),
    ])
  }
  useEffect(() => {
    const hash = () => setRoute(currentPage())
    const keyboard = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {event.preventDefault(); setSearchOpen(value => !value)}
      if (event.key === 'Escape') {setSearchOpen(false); setHelpOpen(false); setMobile(false)}
    }
    window.addEventListener('hashchange', hash)
    window.addEventListener('keydown', keyboard)
    return () => {window.removeEventListener('hashchange', hash); window.removeEventListener('keydown', keyboard)}
  }, [])
  useEffect(() => {
    if (workspaces.data?.length && !workspace) workspaceChanged(workspaces.data[0].id)
  }, [workspaces.data, workspace])
  useEffect(() => { if (route !== 'dados') setImportOpen(false) }, [route])
  const context = workspace ? {
    base, dataset, datasets, workspace, profile: profile.data, profileLoading: profile.isLoading, status: status.data,
    history: history.data || [], navigate, select, refresh, openSQL, sqlDraft, importOpen, openImport,
  } : null
  const matchingPages = routes.filter(item => item.title.toLowerCase().includes(search.toLowerCase())).slice(0, 6)
  const matchingDatasets = datasets.filter(item => item.name.toLowerCase().includes(search.toLowerCase())).slice(0, 4)
  return <div className={`app ${slim ? 'slim' : ''} ${mobile ? 'mobile-open' : ''}`}>
    {mobile && <button className="scrim" aria-label="Fechar navegação" onClick={() => setMobile(false)}/>}
    <aside className="sidebar" aria-label="Navegação principal">
      <a className="brand" href="#inicio" onClick={() => navigate('inicio')}><span className="brand-mark"><Activity size={23} strokeWidth={2.45}/></span><span className="brand-name"><b>Insight</b><small>AI ANALYTICS</small></span></a>
      <div className="work-switch"><div className="work-icon"><Layers3 size={15}/></div><select aria-label="Workspace ativo" value={workspaceID} onChange={event => workspaceChanged(event.target.value)}>
        {(workspaces.data || []).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select><ChevronDown size={13} className="work-chevron"/></div>
      <nav>{navigation.map(group => <div className="nav-group" key={group.section}><div className="nav-caption">{group.section}</div>{group.links.map(link => <a
        key={link.key} href={'#' + link.key} title={link.title} aria-current={route === link.key ? 'page' : undefined} className={route === link.key ? 'active' : ''} onClick={() => navigate(link.key)}>
        <link.icon size={17}/><span>{link.title}</span>{route === link.key && <i/>}
      </a>)}</div>)}</nav>
      <div className="sidebar-bottom"><button className="sidebar-demo" onClick={() => navigate('modelos')} title="Estado do provedor"><span className="demo-mark"><FlaskConical size={15}/></span><span><b>{status.data?.configured ? 'Groq configurado' : 'Modo demonstração'}</b><small>{status.data?.configured ? 'IA habilitada' : 'Motor analítico local'}</small></span><ChevronRight size={14}/></button></div>
    </aside>
    <div className="main-area">
      <header className="topbar">
        <div className="breadcrumbs">
          <button className="icon-button desk-toggle" aria-label="Recolher navegação" onClick={() => setSlim(!slim)}><PanelLeftClose size={18}/></button>
          <button className="icon-button mobile-toggle" aria-label="Abrir navegação" onClick={() => setMobile(true)}><Menu size={20}/></button>
          <span>Workspace</span><ChevronRight size={14}/><b>{page.title}</b>
        </div>
        <div className="top-actions">
          <button className="search-button" onClick={() => {setSearch(''); setSearchOpen(true)}}><Search size={15}/><span>Buscar…</span><kbd>Ctrl K</kbd></button>
          <label className="dataset-select"><Database size={15}/><select aria-label="Dataset ativo" value={dataset?.id || ''} onChange={event => select(event.target.value)}>
            {!datasets.length && <option value="">Sem dataset ativo</option>}{datasets.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select><ChevronDown size={13}/></label>
          <button className="icon-button help-button" aria-label="Ajuda rápida" onClick={() => setHelpOpen(true)}><CircleHelp size={19}/></button>
        </div>
      </header>
      <main className="content" id="main">
        <ErrorBox error={workspaces.error || list.error || profile.error}/>
        {!context ? !workspaces.error && <Busy/> : <Suspense fallback={<Busy/>}>
          {route === 'inicio' && <Home ctx={context}/>}
          {route === 'dados' && <DataPage key={base} ctx={context}/>}
          {route === 'explorar' && <Explorer key={dataset?.id} ctx={context}/>}
          {route === 'qualidade' && <Quality key={dataset?.id} ctx={context}/>}
          {route === 'sql' && <Studio key={base} ctx={context}/>}
          {route === 'ia' && <Assistant ctx={context}/>}
          {route === 'visualizacoes' && <Charts key={dataset?.id} ctx={context}/>}
          {route === 'relatorios' && <Reports key={base} ctx={context}/>}
          {route === 'conexoes' && <Connections ctx={context}/>}
          {route === 'modelos' && <Models ctx={context}/>}
          {route === 'preferencias' && <PreferencesPage key={base} ctx={context} changeWorkspace={workspaceChanged}/>}
        </Suspense>}
      </main>
      <footer className="footer"><span><span className="online-dot"/> Motor analítico local</span><span><Database size={12}/> DuckDB <span className="footer-separator">·</span> Insight AI Analytics</span></footer>
    </div>
    {searchOpen && <div className="overlay" onClick={() => setSearchOpen(false)}><section className="dialog search-dialog" role="dialog" aria-modal="true" aria-label="Buscar no workspace" onClick={event => event.stopPropagation()}>
      <div className="search-field"><Search size={20}/><input autoFocus placeholder="Buscar página ou dataset…" value={search} onChange={event => setSearch(event.target.value)}/><button className="icon-button" onClick={() => setSearchOpen(false)} aria-label="Fechar"><X size={19}/></button></div>
      <div className="search-results">{matchingPages.map(item => <button key={item.key} onClick={() => {navigate(item.key); setSearchOpen(false)}}><item.icon size={17}/>{item.title}<ArrowRight size={15}/></button>)}
        {matchingDatasets.map(item => <button key={item.id} onClick={() => {select(item.id); navigate('explorar'); setSearchOpen(false)}}><Database size={17}/>{item.name}<ArrowRight size={15}/></button>)}
        {!matchingPages.length && !matchingDatasets.length && <p>Nenhum resultado.</p>}</div>
    </section></div>}
    {helpOpen && <div className="overlay" onClick={() => setHelpOpen(false)}><section className="dialog" role="dialog" aria-modal="true" aria-label="Ajuda do workspace" onClick={event => event.stopPropagation()}>
      <div className="panel-heading"><h2>Ajuda do workspace</h2><button className="icon-button" onClick={() => setHelpOpen(false)} aria-label="Fechar"><X size={18}/></button></div>
      <div className="dialog-body stack"><p><BookOpen size={16}/> Abra a busca com <kbd>Ctrl K</kbd> e encontre páginas e datasets.</p><p><Blocks size={16}/> Alterne o dataset ativo na barra superior.</p><p><ArrowDownToLine size={16}/> Exporte resultados no SQL Studio.</p><p><Bell size={16}/> Confira o estado do Groq em Modelos de IA.</p></div>
    </section></div>}
  </div>
}

createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><App/></QueryClientProvider>)
