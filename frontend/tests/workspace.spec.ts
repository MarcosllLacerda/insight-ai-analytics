import { expect, test } from '@playwright/test'

test('visão geral usa dados do catálogo e adapta o layout móvel', async ({page}) => {
  await page.goto('/')
  await expect(page.getByRole('heading',{name:'Visão geral'})).toBeVisible()
  await expect(page.getByText('2.602',{exact:true})).toBeVisible()
  await expect(page.getByRole('img',{name:'Gráfico de Receita com 12 valores'})).toBeVisible()
  await page.getByLabel('Período do gráfico').selectOption('3')
  await expect(page.getByRole('img',{name:'Gráfico de Receita com 3 valores'})).toBeVisible()
  await page.setViewportSize({width:390,height:844})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.getByRole('button',{name:'Abrir navegação'}).click()
  await page.getByRole('link',{name:'Qualidade & perfil'}).click()
  await expect(page.getByRole('heading',{name:'Qualidade & perfil'})).toBeVisible()
  await expect(page.getByText('99,99%').first()).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('importa, explora, transforma e preserva o isolamento de workspace', async ({page, request}) => {
  const response=await request.post('/api/workspaces',{data:{name:'Teste Playwright'}})
  expect(response.ok()).toBeTruthy()
  const workspace=await response.json()
  try {
    await page.goto('/#dados')
    await page.getByLabel('Workspace ativo').selectOption(workspace.id)
    await page.getByRole('button',{name:'Importar dados'}).click()
    await page.getByLabel('Arquivos para importar').setInputFiles({
      name:'observacoes.csv', mimeType:'text/csv', buffer:Buffer.from('key,value\nA,5\nA,5\nB,7\n'),
    })
    await page.getByRole('button',{name:'Pré-visualizar'}).click()
    await expect(page.getByText('3 aceitos · 0 rejeitados · 0 convertidos')).toBeVisible()
    await page.getByRole('button',{name:'Importar',exact:true}).click()
    await page.getByRole('button',{name:'Concluir'}).click()
    await page.getByRole('button',{name:'Transformar',exact:true}).click()
    await page.getByRole('button',{name:'Pré-visualizar'}).click()
    await expect(page.getByText('2 registros no resultado')).toBeVisible()
    await page.getByRole('button',{name:'Salvar derivação'}).click()
    await expect(page.getByRole('button',{name:'observacoes derivado',exact:true})).toBeVisible()
    await page.getByRole('link',{name:'Explorar dados'}).click()
    await expect(page.getByRole('heading',{name:'observacoes derivado'})).toBeVisible()
    await page.getByLabel('Filtrar registros').fill('B')
    await expect(page.getByRole('cell',{name:'B',exact:true})).toBeVisible()
    await expect(page.getByRole('cell',{name:'A',exact:true})).toHaveCount(0)
    await page.getByLabel('Workspace ativo').selectOption('demo')
    await expect(page.getByRole('heading',{name:'Retail Analytics'})).toBeVisible()
    await expect(page.getByLabel('Dataset ativo').locator('option',{hasText:'observacoes'})).toHaveCount(0)
  } finally {
    await request.delete('/api/workspaces/'+workspace.id)
  }
})

test('executa SQL no Monaco e exporta o resultado', async ({page}) => {
  await page.goto('/#sql')
  await expect(page.locator('.monaco-editor')).toBeVisible()
  await page.getByRole('button',{name:'Executar consulta'}).click()
  await expect(page.getByRole('cell',{name:'Eletrônicos',exact:true})).toBeVisible({timeout:18_000})
  const download=page.waitForEvent('download')
  await page.getByRole('button',{name:'Exportar CSV'}).click()
  expect((await download).suggestedFilename()).toBe('resultado.csv')
})

test('calcula uma visualização e o relatório demonstrativo', async ({page}) => {
  await page.goto('/#visualizacoes')
  await page.getByRole('button',{name:'Gerar prévia'}).click()
  await expect(page.getByRole('img',{name:'Gráfico de Valor com 4 valores'})).toBeVisible({timeout:18_000})
  await page.getByRole('link',{name:'Relatórios'}).click()
  await page.getByRole('button',{name:'Resumo de vendas'}).click()
  await page.getByRole('button',{name:'Calcular evidências'}).click()
  await expect(page.getByRole('heading',{name:'Evidências do relatório'})).toBeVisible({timeout:18_000})
})

test('responde contagem local com evidência sem enviar dados ao provedor', async ({page}) => {
  await page.goto('/#ia')
  await expect(page.getByText('Groq não configurado',{exact:true})).toBeVisible()
  await page.locator('.suggestions').getByRole('button',{name:'Quantos registros estão disponíveis?'}).click()
  await page.getByRole('button',{name:'Enviar pergunta'}).click()
  await expect(page.getByRole('cell',{name:'2602',exact:true})).toBeVisible({timeout:18_000})
  await page.getByText('Evidências e SQL executado').click()
  await expect(page.getByText('retail_sales · v1',{exact:true})).toBeVisible()
  await page.getByRole('button',{name:'Abrir SQL Studio'}).click()
  await expect(page.locator('.monaco-editor')).toBeVisible()
})

test('cria e seleciona um workspace por preferências', async ({page, request}) => {
  const name = 'Workspace de verificação ' + Date.now()
  try {
    await page.goto('/#preferencias')
    await page.getByLabel('Novo workspace').fill(name)
    await page.getByRole('button',{name:'Criar',exact:true}).click()
    await expect(page.getByLabel('Nome',{exact:true})).toHaveValue(name)
    await expect(page.getByLabel('Dataset ativo')).toHaveValue('')
  } finally {
    const available=await (await request.get('/api/workspaces')).json()
    const workspace=available.find((item:{name:string;id:string})=>item.name===name)
    if(workspace) await request.delete('/api/workspaces/'+workspace.id)
  }
})

test('recupera o histórico e o original após recarregar o catálogo', async ({page, request}) => {
  const response=await request.post('/api/workspaces',{data:{name:'Teste originais no navegador'}})
  expect(response.ok()).toBeTruthy()
  const workspace=await response.json()
  try {
    await page.goto('/#dados')
    await page.getByLabel('Workspace ativo').selectOption(workspace.id)
    await page.getByRole('button',{name:'Importar dados'}).click()
    await page.getByLabel('Arquivos para importar').setInputFiles({
      name:'amostra.csv', mimeType:'text/csv', buffer:Buffer.from('codigo,medida\n001,3\n002,4\n'),
    })
    await page.getByLabel('Conservar os arquivos originais neste workspace').check()
    await page.getByRole('button',{name:'Importar',exact:true}).click()
    await expect(page.getByText('2 aceitos · 0 rejeitados · 0 convertidos')).toBeVisible()
    await page.getByRole('button',{name:'Concluir'}).click()
    await page.reload()
    await page.getByRole('button',{name:/Importação · 1\/1 arquivos/}).click()
    await expect(page.getByText('2 aceitos · 0 rejeitados · 0 convertidos')).toBeVisible()
    await page.getByRole('button',{name:'Concluir'}).click()
    await page.getByRole('button',{name:'Originais',exact:true}).click()
    const original=page.getByRole('link',{name:'amostra.csv',exact:true})
    const href=await original.getAttribute('href')
    expect(href).toContain('/originals/')
    const bytes=await request.get(href!)
    expect(await bytes.text()).toBe('codigo,medida\n001,3\n002,4\n')
  } finally {
    await request.delete('/api/workspaces/'+workspace.id)
  }
})
