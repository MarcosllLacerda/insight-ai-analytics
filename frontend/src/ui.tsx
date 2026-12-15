import { ArrowDown, ArrowUp, Database, FileQuestion, LoaderCircle, MoveUpRight, type LucideIcon } from 'lucide-react'
import { type ReactNode } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { number, type Result, type Value } from './api'

export const colors = ['#9a7afb', '#5087f7', '#28cdb7', '#f6b768', '#fa85ab', '#94a8ca']

export function Intro({ icon: Icon, title, text, actions }: { icon: LucideIcon; title: string; text: string; actions?: ReactNode }) {
  return <div className="intro"><div><div className="section-icon"><Icon size={20}/></div><h1>{title}</h1><p>{text}</p></div>{actions}</div>
}
export function Panel({ title, detail, actions, children, className = '' }: { title?: string; detail?: string; actions?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={`panel ${className}`}>{title && <div className="panel-heading"><div><h2>{title}</h2>{detail && <p>{detail}</p>}</div>{actions}</div>}{children}</section>
}
export function Metric({ icon: Icon, title, value, hint, tone = 'purple' }: { icon: LucideIcon; title: string; value: string; hint: string; tone?: string }) {
  return <div className="metric"><div className={`metric-icon ${tone}`}><Icon size={17}/></div><div className="metric-caption">{title}</div><strong>{value}</strong><small>{hint}</small></div>
}
export function Empty({ title, text, children }: { title: string; text?: string; children?: ReactNode }) {
  return <div className="empty"><FileQuestion size={24}/><strong>{title}</strong>{text && <p>{text}</p>}{children}</div>
}
export function Busy() { return <div className="empty" role="status"><LoaderCircle className="spin" size={22}/>Carregando…</div> }
export function ErrorBox({ error }: {error: unknown}) {
  return error ? <div className="error-box" role="alert">{error instanceof Error ? error.message : String(error)}</div> : null
}
export function Action({ icon: Icon, label, detail, onClick }: { icon: LucideIcon; label: string; detail: string; onClick: () => void }) {
  return <button className="quick-action" onClick={onClick}><span className="action-icon"><Icon size={18}/></span><span><b>{label}</b><small>{detail}</small></span><MoveUpRight className="quick-arrow" size={14}/></button>
}
const stringify = (v: Value) => v == null ? null : typeof v === 'object' ? JSON.stringify(v) : typeof v === 'boolean' ? v ? 'Sim' : 'Não' : String(v)
export function DataTable({ result, sort, desc, onSort, visible }: { result: Result; sort?: string; desc?: boolean; onSort?: (col: string) => void; visible?: string[] }) {
  const show = result.columns.map((col, i) => ({col, i})).filter(x => !visible || visible.includes(x.col))
  return <div className="table-wrap"><table><thead><tr><th className="row-index" scope="col">#</th>{show.map(({col, i}) => <th key={i} scope="col">{onSort ? <button className="th-sort" onClick={() => onSort(col)}>{col}{sort === col && (desc ? <ArrowDown size={13}/> : <ArrowUp size={13}/>)}</button> : col}</th>)}</tr></thead>
    <tbody>{result.rows.map((row, n) => <tr key={n}><td className="row-index">{(result.offset || 0) + n + 1}</td>{show.map(({i}) => {
      const value = stringify(row[i])
      return <td key={i} title={value ?? undefined}>{value ?? <span className="null">NULL</span>}</td>
    })}</tr>)}</tbody></table>
    {!result.rows.length && <Empty title="Nenhum registro encontrado"/>}
  </div>
}
export function DatasetBadge({ synthetic }: {synthetic: boolean}) {
  return <span className={`tag ${synthetic ? 'tag-purple' : ''}`}><Database size={12}/>{synthetic ? 'Sintético' : 'Importado'}</span>
}
export function Chart({ data, type = 'area', color = colors[0], height = 239, valueLabel = 'Valor', compact = false }: {
  data: {label: string; value: number}[]; type?: string; color?: string; height?: number; valueLabel?: string; compact?: boolean
}) {
  if (!data.length) return <Empty title="Sem valores para o gráfico"/>
  const tooltip = <Tooltip contentStyle={{background: '#182239', border: '1px solid #2b3650', borderRadius: 9, color: '#f5f5fa'}}
    labelStyle={{color: '#c9d2e5'}} labelFormatter={value => String(value ?? '')} formatter={value => [number(Number(value), 2), valueLabel]}/>
  const chartProps = {data, margin: {top: 12, right: 8, bottom: 0, left: -10}}
  const axes = <>
    <CartesianGrid stroke="#26314a" strokeDasharray="3 5" vertical={false}/>
    <XAxis dataKey="label" tick={{fill: '#96a3bd', fontSize: 11}} tickLine={false} axisLine={false} tickMargin={10} minTickGap={compact ? 25 : 9}/>
    <YAxis tick={{fill: '#96a3bd', fontSize: 11}} tickLine={false} axisLine={false} tickFormatter={v => Math.abs(v) >= 1000 ? `${number(v / 1000, 1)} mil` : number(v, 1)} width={67}/>
    {tooltip}
  </>
  return <div className="chart" style={{height}} role="img" aria-label={`Gráfico de ${valueLabel} com ${data.length} valores`}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      {type === 'pie' ? <PieChart>{tooltip}<Pie isAnimationActive={false} data={data} dataKey="value" nameKey="label" innerRadius="48%" outerRadius="77%">{data.map((_, i) => <Cell key={i} fill={colors[i % colors.length]} stroke="#121a2d"/>)}</Pie></PieChart> :
        type === 'bar' ? <BarChart {...chartProps}>{axes}<Bar isAnimationActive={false} dataKey="value" fill={color} radius={[5, 5, 0, 0]} maxBarSize={58}/></BarChart> :
        type === 'line' ? <LineChart {...chartProps}>{axes}<Line isAnimationActive={false} dataKey="value" stroke={color} type="monotone" strokeWidth={2.6} dot={false}/></LineChart> :
        <AreaChart {...chartProps}>{axes}<defs><linearGradient id="chart-fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={.27}/><stop offset="100%" stopColor={color} stopOpacity={.02}/></linearGradient></defs><Area isAnimationActive={false} dataKey="value" stroke={color} strokeWidth={2.8} fill="url(#chart-fill)" type="monotone" dot={{r: 3, fill: '#121a2d', strokeWidth: 1.8}}/></AreaChart>}
    </ResponsiveContainer>
  </div>
}
export function Donut({ distribution, count }: { distribution: Record<string, number>; count: number }) {
  const names = Object.entries(distribution)
  return <div className="donut-layout">
    <div className="donut">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <PieChart><Pie isAnimationActive={false} data={names.map(([label, value]) => ({label,value}))} dataKey="value" nameKey="label" innerRadius="72%" outerRadius="94%" startAngle={90} endAngle={-270} paddingAngle={4} cornerRadius={4} stroke="none">
          {names.map(([key], i) => <Cell key={key} fill={colors[i % colors.length]}/>)}
        </Pie></PieChart>
      </ResponsiveContainer><div className="donut-text"><b>{count}</b><small>colunas</small></div>
    </div>
    <div className="donut-legend">{names.map(([label, value], i) => <div key={label}><i style={{background: colors[i % colors.length]}}/><span>{label}</span><b>{value}</b></div>)}</div>
  </div>
}
