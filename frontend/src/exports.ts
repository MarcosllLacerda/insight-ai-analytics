import { csv, download, type Result } from './api'

const escapeHtml = (value: unknown) => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[char] || char))
const escapeMd = (value: unknown) => String(value ?? '').replaceAll('|','\\|').replace(/[\r\n]+/g,' ')

export function chartSVG(container: HTMLElement | null) {
  const svg = container?.querySelector('svg.recharts-surface')
  if (!svg) return ''
  const clone = svg.cloneNode(true) as SVGElement
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
  clone.setAttribute('style','background:#121b2e;font-family:system-ui,sans-serif')
  return new XMLSerializer().serializeToString(clone)
}

export type ReportSection = { title: string; body: string }

export function reportExport(format: string, title: string, description: string, sql: string, result?: Result, visual = '', sections: ReportSection[] = []) {
  const date = new Date().toISOString()
  const id = result?.id || 'Pendente de execução'
  if (format === 'csv' && result) {csv(result, 'relatorio.csv'); return}
  if (format === 'json') {
    download('relatorio.json', JSON.stringify({title, description, sections, date, sql, result}, null, 2), 'application/json')
    return
  }
  if (format === 'md') {
    const rows = result ? [
      '| ' + result.columns.map(escapeMd).join(' | ') + ' |',
      '| ' + result.columns.map(()=>'---').join(' | ') + ' |',
      ...result.rows.map(row=>'| '+row.map(escapeMd).join(' | ')+' |'),
    ] : []
    const narrative = sections.flatMap(section => [`## ${section.title.replace(/[\r\n]+/g,' ')}`, section.body])
    const references = result?.evidence?.datasets.map(item=>`- ${item.table} v${item.version} · \`${item.hash}\``) || []
    download('relatorio.md', [`# ${title}`,description,...narrative,`Gerado em ${date}`,`Execução · ${id}`,
      '~~~sql\n'+sql+'\n~~~',...rows,...references].join('\n\n').replace(/\|\n\n\|/g,'|\n|'), 'text/markdown;charset=utf-8')
    return
  }
  const header = result?.columns.map(value=>'<th>'+escapeHtml(value)+'</th>').join('') || ''
  const rows = result?.rows.map(row=>'<tr>'+row.map(value=>'<td>'+escapeHtml(value)+'</td>').join('')+'</tr>').join('') || ''
  const evidence = result?.evidence?.datasets.map(item=>`<li>${escapeHtml(item.table)} v${item.version} · <code>${escapeHtml(item.hash)}</code></li>`).join('') || ''
  const narrative = sections.map(section => `<section><h2>${escapeHtml(section.title)}</h2><p style="white-space:pre-wrap">${escapeHtml(section.body)}</p></section>`).join('')
  const html = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>${escapeHtml(title)}</title>
    <style>body{font:14px system-ui;margin:36px;color:#172037}table{border-collapse:collapse;width:100%}td,th{padding:7px;border:1px solid #ccd3df;text-align:left}pre{white-space:pre-wrap;background:#eee;padding:12px}svg{max-width:100%}code{overflow-wrap:anywhere}</style>
    <h1>${escapeHtml(title)}</h1><p>${escapeHtml(description)}</p>${narrative}<p>Gerado em ${date} · execução ${escapeHtml(id)}</p>
    <pre>${escapeHtml(sql)}</pre>${result ? '<table><thead><tr>'+header+'</tr></thead><tbody>'+rows+'</tbody></table>' : ''}${visual}<ul>${evidence}</ul></html>`
  if (format === 'pdf') {
    const frame = document.createElement('iframe')
    frame.title = 'Impressão do relatório'
    frame.style.cssText = 'position:fixed;width:0;height:0;border:0;right:0;bottom:0'
    frame.onload = () => {
      const content = frame.contentWindow
      if (!content) { frame.remove(); return }
      content.addEventListener('afterprint', () => frame.remove(), {once:true})
      content.focus()
      content.print()
    }
    frame.srcdoc = html
    document.body.append(frame)
  } else download('relatorio.html',html,'text/html;charset=utf-8')
}
