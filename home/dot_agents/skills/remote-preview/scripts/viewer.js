const $ = id => document.getElementById(id)
const main = document.querySelector('main')
const initial = Number(new URLSearchParams(location.hash.slice(1)).get('page')) || 1
let active, requested, loaded, serial = 0, first = true, lastStatus = ''
let zoom = 0, timer

function status(text, state = '') {
  $('signal').dataset.state = state
  $('status').textContent = text
}
function ready(info) {
  status(info.status || (info.live ? '实时同步' : '固定快照'),
    info.status ? '' : info.live ? 'live' : 'frozen')
}
function index() {
  if (!active) return 0
  const list = active.pages
  let a = 0, b = list.length
  while (b - a > 1) {
    const m = (a + b) >> 1
    if (list[m].offsetTop - main.offsetTop <= main.scrollTop + 25) a = m
    else b = m
  }
  return a
}
function position() {
  if (!active) return [initial, 0, 0]
  const i = index(), el = active.pages[i]
  return [i + 1, (main.scrollTop - el.offsetTop + main.offsetTop) / el.offsetHeight,
    main.scrollLeft / main.scrollWidth]
}
function go(n, fraction = 0, left = 0) {
  if (!active) return
  n = Math.max(1, Math.min(active.pages.length, Math.round(n) || 1))
  const el = active.pages[n - 1]
  main.scrollTop = el.offsetTop - main.offsetTop + fraction * el.offsetHeight - (fraction ? 0 : 10)
  main.scrollLeft = left * main.scrollWidth
  $('page').value = n
}
function changeZoom(factor) {
  if (!active) return
  const pos = position()
  zoom = factor ? Math.max(.3, Math.min(4, active.scale * factor)) : 0
  layout(active, pos)
}
$('prev').onclick = () => go(index())
$('next').onclick = () => go(index()+2)
$('page').onchange = () => go(Number($('page').value))
$('page').onkeydown = e => { if (e.key === 'Enter') e.target.blur() }
$('less').onclick = () => changeZoom(.8)
$('more').onclick = () => changeZoom(1.25)
$('fit').onclick = () => changeZoom(0)
main.onscroll = () => {
  if (active && document.activeElement !== $('page')) $('page').value = index()+1
}
window.onresize = () => {
  clearTimeout(timer)
  timer = setTimeout(() => { if (active && !zoom) layout(active, position()) }, 160)
}

async function paint(view, el) {
  const marker = {}
  el.marker = marker
  try {
    const page = await view.pdf.getPage(Number(el.dataset.page))
    if (el.marker !== marker || view !== active) return
    const viewport = page.getViewport({scale: view.scale})
    const dpr = Math.min(devicePixelRatio || 1, 2.5, Math.sqrt(10000000 / (viewport.width * viewport.height)))
    const canvas = document.createElement('canvas')
    canvas.width = Math.ceil(viewport.width * dpr)
    canvas.height = Math.ceil(viewport.height * dpr)
    const task = page.render({canvasContext:canvas.getContext('2d'), viewport, transform:[dpr,0,0,dpr,0,0]})
    el.task = task
    await task.promise
    if (el.marker !== marker || view !== active) return
    const anchor = position()
    el.style.width = viewport.width + 'px'
    el.style.height = viewport.height + 'px'
    el.replaceChildren(canvas)
    if (el.dataset.page < anchor[0]) go(...anchor)
  } catch(e) {
    if (view === active && el.marker === marker && e.name !== 'RenderingCancelledException')
      el.textContent = '页面暂时无法渲染'
  }
}
function release(el) {
  el.marker = null
  el.task?.cancel()
  el.task = null
  el.replaceChildren()
}
function layout(view, pos) {
  view.observer?.disconnect()
  view.pages.forEach(release)
  view.scale = zoom || Math.min(1.65, Math.max(120,main.clientWidth-30) / view.base.width)
  $('fit').textContent = zoom ? Math.round(100*zoom) + '%' : '适宽'
  const observer = new IntersectionObserver(changes => {
    if (view.observer !== observer || view !== active) return
    for (const entry of changes) {
      if (entry.isIntersecting) paint(view,entry.target)
      else release(entry.target)
    }
  }, {root:main,rootMargin:'70% 0px'})
  view.observer = observer
  for (const el of view.pages) {
    el.style.width = view.scale*view.base.width + 'px'
    el.style.height = view.scale*view.base.height + 'px'
    observer.observe(el)
  }
  go(...pos)
}
async function renderPDF(url, id) {
  const lib = await import('./pdfjs/legacy/build/pdf.mjs')
  lib.GlobalWorkerOptions.workerSrc = new URL('pdfjs/legacy/build/pdf.worker.mjs',location.href).href
  const resource = name => new URL('pdfjs/'+name+'/',location.href).href
  const task = lib.getDocument({url:new URL(url,location.href).href,
    cMapUrl:resource('cmaps'),cMapPacked:true,standardFontDataUrl:resource('standard_fonts'),
    wasmUrl:resource('wasm'),iccUrl:resource('iccs'),isEvalSupported:false,disableRange:true})
  let pdf, base
  try {
    pdf = await task.promise
    base = (await pdf.getPage(1)).getViewport({scale:1})
  } catch(e) { await task.destroy(); throw e }
  if (id !== serial) return task.destroy()
  const pos = position()
  const old = active
  old?.observer.disconnect()
  const wrap = document.createElement('section')
  const pages = Array.from({length:pdf.numPages}, (_,i) => {
    const el = document.createElement('article')
    el.dataset.page = i+1
    wrap.append(el)
    return el
  })
  $('tools').hidden = false
  $('total').textContent = '/ '+pdf.numPages
  main.replaceChildren(wrap)
  active = {pdf,pages,base,task}
  layout(active,pos)
  if (old) {
    old.pages.forEach(release)
    old.task.destroy().catch(()=>{})
  }
}
async function render(info) {
  if (loaded === info.version) {
    if (lastStatus !== info.status) ready(info)
    lastStatus = info.status
    return
  }
  if (requested === info.version) return
  requested = info.version
  const id = ++serial, ext = info.main.split('.').pop().replace(/^markdown$/, 'md'), url = info.version+'/'+info.main
  document.title = $('name').textContent = info.name
  const download = $('download')
  // Older services may still be running when the viewer assets are updated.
  download.href = info.download || url
  download.download = info.name
  download.title = '下载原件 · ' + info.name
  download.hidden = false
  status(first ? '载入中' : '更新中')
  try {
    if (ext === 'pdf') await renderPDF(url,id)
    else {
      let el
      if (['html','htm','md'].includes(ext)) {
        el = document.createElement('iframe')
        el.title = info.name
        el.setAttribute('sandbox',ext === 'md' ? 'allow-same-origin' : 'allow-scripts')
        el.src = ext === 'md' ? info.version+'/rendered.html' : url
      } else if (['txt','csv','json'].includes(ext)) {
        el = document.createElement('pre')
        const res = await fetch(url)
        if (!res.ok) throw Error()
        el.textContent = await res.text()
      } else {
        el = new Image()
        el.alt = info.name
        el.src = url
        await el.decode()
        el.classList.toggle('large',!!main.querySelector('.large'))
        el.onclick = () => el.classList.toggle('large')
      }
      if (id !== serial) return
      const y = ext === 'md' ? main.querySelector('iframe')?.contentWindow?.scrollY || 0 : main.scrollTop
      const x = main.scrollLeft
      if (ext === 'md') el.onload = () => el.contentWindow.scrollTo(0,y)
      main.replaceChildren(el)
      main.scrollTo(x,y)
    }
    if (id !== serial) return
    first = false
    loaded = info.version
    lastStatus = info.status
    ready(info)
  } catch(e) {
    if (id !== serial) return
    requested = null
    status('暂时无法显示，等待文件更新')
    if (first) main.textContent = '请检查文件是否完整。也可以下载原件，在本地打开。'
  }
}
const events = new EventSource('events')
events.onmessage = e => { const info = JSON.parse(e.data); render(info); if(!info.live) events.close() }
events.onerror = () => { lastStatus = null; status('连接中断，正在重连') }
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) fetch('state').then(r=>r.json()).then(render).catch(()=>status('连接已断开'))
})
