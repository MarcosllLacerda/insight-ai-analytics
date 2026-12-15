import { expect, test } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'

const modules = [
  ['inicio','Visão geral','01-home'], ['dados','Meus dados','02-datasets'],
  ['explorar','Explorar dados','03-data-explorer'], ['qualidade','Qualidade & perfil','04-data-quality'],
  ['sql','SQL Studio','05-sql-studio'], ['ia','IA Analítica','06-ai-analytics'],
  ['visualizacoes','Visualizações','07-visualizations'], ['relatorios','Relatórios','08-reports'],
  ['conexoes','Conexões','09-connections'], ['modelos','Modelos de IA','10-ai-models'],
  ['preferencias','Preferências','11-preferences'],
]
test('capture os onze módulos reais',async({page})=>{
  test.skip(!process.env.INSIGHT_CAPTURE,'Captura explícita com INSIGHT_CAPTURE=1.')
  test.setTimeout(180_000)
  const output=path.resolve(process.cwd(),process.env.INSIGHT_CAPTURE_DIR || '../docs/screenshots')
  await mkdir(output,{recursive:true})
  for(const [route,title,file] of modules){
    await page.goto('/#'+route)
    await expect(page.getByRole('heading',{name:title, exact:true})).toBeVisible()
    await expect(page.getByLabel('Dataset ativo')).toContainText('Retail Analytics')
    if(route==='inicio') await expect(page.getByRole('img',{name:'Gráfico de Receita com 12 valores'})).toBeVisible()
    if(route==='dados') await expect(page.getByRole('heading',{name:'Catálogo de dados'})).toBeVisible()
    if(route==='sql'){
      await expect(page.locator('.monaco-editor')).toBeVisible()
      await page.getByRole('button',{name:'Executar consulta'}).click()
      await expect(page.getByRole('cell',{name:'Eletrônicos',exact:true})).toBeVisible()
    }
    if(route==='ia'){
      await page.locator('.suggestions').getByRole('button',{name:'Quantos registros estão disponíveis?'}).click()
      await page.getByRole('button',{name:'Enviar pergunta'}).click()
      await expect(page.getByRole('cell',{name:'2602',exact:true})).toBeVisible()
    }
    if(route==='visualizacoes'){
      await page.getByRole('button',{name:'Gerar prévia'}).click()
      await expect(page.getByRole('img')).toBeVisible()
    }
    if(route==='relatorios'){
      await page.getByRole('button',{name:'Resumo de vendas'}).click()
      await page.getByRole('button',{name:'Calcular evidências'}).click()
      await expect(page.getByRole('heading',{name:'Evidências do relatório'})).toBeVisible()
    }
    await page.screenshot({path:path.join(output,file+'.png'),fullPage:true,animations:'disabled'})
  }
  await page.setViewportSize({width:390,height:844})
  for(const [route,title] of modules){
    await page.goto('/#'+route)
    await expect(page.getByRole('heading',{name:title,exact:true})).toBeVisible()
    expect(await page.evaluate(()=>document.documentElement.scrollWidth),title).toBeLessThanOrEqual(390)
    if(route==='inicio'){
      await expect(page.getByRole('img',{name:'Gráfico de Receita com 12 valores'})).toBeVisible()
      await page.screenshot({path:path.join(output,'01-home-mobile.png'),fullPage:true,animations:'disabled'})
    }
  }
})
