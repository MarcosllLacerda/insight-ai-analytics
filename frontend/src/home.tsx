import { Activity, ArrowDownToLine, ArrowRight, ArrowUpRight, CalendarDays, Check, ChevronRight, CircleDot, CodeXml, Database, DatabaseZap, Layers3, ListFilter, Radio, ShieldCheck, Sparkles, Table2, Upload, Workflow } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api, money, number, shortDate, type Artifact } from './api'
import { Action, Busy, Chart, Donut, Empty, Metric, Panel } from './ui'
import type { PageContext } from './main'

const monthLabels = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']
export function Home({ctx}: {ctx: PageContext}) {
  const {dataset, profile, navigate, openImport, status, history, openSQL, base} = ctx
  const charts = useQuery({queryKey: [base, 'chart'], queryFn: () => api<Artifact[]>(base + '/artifacts/chart')})
  const [period, setPeriod] = useState('12')
  const displayNumber = (value: number | undefined, digits = 0) =>
    number(value, digits, ctx.workspace.preferences.number_format)
  const stats = profile?.profile
  const overview = profile?.overview
  const retail = dataset?.source === 'demo' && dataset.table_name === 'retail_sales'
  const metricName = retail ? 'Receita' : overview?.metric || 'Registros'
  const points = (overview?.series || []).slice(-Number(period)).map((item, _, all) => ({
    label: all[0].period.slice(0, 4) === all[all.length-1].period.slice(0, 4) ? monthLabels[Number(item.period.slice(5))-1] : item.period,
    value: item.value,
  }))
  const metricTotal = points.reduce((sum, point) => sum + point.value, 0)
  const chartValue = retail ? money(metricTotal) : number(metricTotal, 2)
  const rangeYears = overview?.series.map(x => x.period.slice(0, 4)) || []
  const year = rangeYears.length ? rangeYears[0] === rangeYears.at(-1) ? rangeYears[0] : `${rangeYears[0]}–${rangeYears.at(-1)}` : ''
  return <>
    <section className="welcome">
      <div className="welcome-content">
        <h1>Visão geral</h1>
        <p>Explore seus dados, acompanhe indicadores e transforme<br className="desktop-break"/> perguntas em análises verificáveis.</p>
        <div className="welcome-buttons"><button className="button primary" onClick={openImport}><Upload size={16}/> Importar dados</button><button className="button glass" onClick={() => navigate('explorar')}><Table2 size={16}/> Explorar dados <ArrowRight size={15}/></button></div>
      </div>
      <div className="hero-art" aria-hidden="true">
        <div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit orbit-three"/>
        <div className="hero-core"><Layers3 size={51} strokeWidth={1.35}/></div>
        <span className="orbit-item orbit-spark"><Sparkles size={23}/></span><span className="orbit-item orbit-code"><CodeXml size={23}/></span>
        <span className="orbit-item orbit-db"><Database size={22}/></span><span className="orbit-item orbit-activity"><Activity size={21}/></span>
        <i className="hero-dot d-one"/><i className="hero-dot d-two"/><i className="hero-dot d-three"/><i className="hero-dot d-four"/>
      </div>
    </section>
    <div className="overview-title"><div><h2>Resumo do dataset</h2><span className="active-file"><Database size={13}/>{dataset?.name || 'Nenhum dataset ativo'}</span>{dataset?.synthetic && <span className="tag tag-purple">Sintético</span>}</div>
      {dataset && <button className="text-button" onClick={() => navigate('qualidade')}>Ver perfil completo <ArrowUpRight size={15}/></button>}</div>
    {ctx.profileLoading ? <Busy/> : dataset && stats ? <>
      <div className="metrics-grid">
        <Metric icon={Table2} title="Registros" value={displayNumber(dataset.rows)} hint="Linhas no dataset"/>
        <Metric icon={Layers3} title="Colunas" value={displayNumber(dataset.schema.length)} hint={`${Object.keys(stats.distribution).length} grupos de tipos`} tone="blue"/>
        <Metric icon={ShieldCheck} title="Completude" value={displayNumber(stats.completeness, 2) + '%'} hint={`${displayNumber(stats.missing)} células ausentes`} tone="green"/>
        <Metric icon={ListFilter} title="Duplicidades" value={displayNumber(stats.duplicates)} hint="Linhas repetidas" tone="amber"/>
      </div>
      <div className="analytics-grid">
        <Panel title={retail ? 'Evolução da receita' : 'Evolução temporal'} detail={retail ? 'Receita após descontos por mês · Retail Analytics' : dataset.name} className="time-panel"
          actions={<label className="period"><CalendarDays size={14}/><select aria-label="Período do gráfico" value={period} onChange={event => setPeriod(event.target.value)}><option value="12">12 meses</option><option value="6">6 meses</option><option value="3">3 meses</option></select></label>}>
          {points.length ? <><div className="chart-caption"><strong>{chartValue}</strong><span><span className="legend-dot"/>{metricName}{year && ` · ${year}`}</span></div><Chart data={points} valueLabel={metricName} height={210}/></>
            : <Empty title="Sem série temporal" text="Selecione um dataset com coluna de data."/>}
        </Panel>
        <Panel title="Tipos de dados" detail="Distribuição das colunas" className="type-panel">
          <Donut distribution={stats.distribution} count={dataset.schema.length}/>
          <div className="type-link"><button className="text-button" onClick={() => navigate('dados')}>Ver esquema <ChevronRight size={15}/></button></div>
        </Panel>
      </div>
    </> : <Panel><Empty title="Comece com um dataset" text="Importe um arquivo para ver o resumo."><button className="button primary" onClick={openImport}><Upload size={16}/> Importar dados</button></Empty></Panel>}
    <div className="home-bottom">
      <Panel title="Atalhos" className="quick-panel"><div className="quick-grid">
        <Action icon={ArrowDownToLine} label="Importar dados" detail="Arquivos locais" onClick={openImport}/>
        <Action icon={CodeXml} label="SQL Studio" detail="Consultar dados" onClick={() => navigate('sql')}/>
        <Action icon={Sparkles} label="IA Analítica" detail={status?.configured ? 'Groq configurado' : 'Groq não configurado'} onClick={() => navigate('ia')}/>
        <Action icon={Workflow} label="Visualizações" detail={charts.data?.length ? `${charts.data.length} salvas` : 'Criar gráficos'} onClick={() => navigate('visualizacoes')}/>
      </div></Panel>
      <Panel title="Consultas recentes" actions={<button className="text-button" onClick={() => navigate('sql')}>Ver SQL Studio <ChevronRight size={14}/></button>} className="history-panel">
        {history.length ? <div className="simple-list">{history.slice(0, 3).map(item => <button key={item.id} onClick={() => openSQL(item.sql)}><CodeXml size={16}/><span><b>{item.sql.replace(/\s+/g, ' ')}</b><small>{ctx.workspace.preferences.date_format === 'ISO' ? item.created_at.slice(0,10) : shortDate(item.created_at)} · {item.status === 'ok' ? `${item.duration_ms} ms` : 'Rejeitada ou interrompida'}</small></span><ChevronRight size={14}/></button>)}</div> :
          <div className="muted-pane"><Radio size={19}/><p>As consultas executadas aparecem aqui.</p></div>}
      </Panel>
    </div>
    {stats && <Panel title="Descobertas verificadas" className="discoveries"><div className="discovery-row"><span><Check size={17}/></span><p><strong>{displayNumber(stats.completeness, 2)}% de completude</strong> no dataset ativo. A medida representa a proporção de células preenchidas.</p><button className="text-button" onClick={() => navigate('qualidade')}>Inspecionar <ArrowRight size={14}/></button></div>
      <div className="discovery-row"><span><CircleDot size={17}/></span><p><strong>{displayNumber(stats.duplicates)} linhas duplicadas</strong> na comparação de todas as colunas.</p><button className="text-button" onClick={() => navigate('qualidade')}>Ver qualidade <ArrowRight size={14}/></button></div></Panel>}
    {!!charts.data?.length && <Panel title="Visualizações recentes"><div className="simple-list">{charts.data.slice(0,3).map(item => <button key={item.id} onClick={() => navigate('visualizacoes')}><DatabaseZap size={17}/><span>{item.title}</span><ChevronRight size={14}/></button>)}</div></Panel>}
  </>
}
