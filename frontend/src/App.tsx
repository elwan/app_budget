import React, { useEffect, useState, useMemo } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, LineChart, Line } from 'recharts'

type Project = {id:number; name:string; category:string|null; budget_initial_xof:number; advance_xof:number; remaining_xof:number; status:string|null; parent_id?:number|null; budget_currency?:string; advance_currency?:string; start_date?:string|null; end_date?:string|null; funding_source?:string|null; is_archived?:boolean}
type Transaction = {id:number; description:string; amount_original:number; currency_original:string; amount_xof:number; transaction_date:string; project:string; project_id?:number; tags?:string[]; transaction_type?:string; recurrence_frequency?:string; payment_method_name?:string; payee_name?:string; funding_source?:string|null; is_archived?:boolean}

const DEFAULT_CATEGORIES = ['Logement','Alimentation','Transport','Santé','Éducation','Loisirs','Vêtements','Épargne/Investissement','Factures & Abonnements','Famille/Enfants','Voyages','Divers']

const suggestCategoryFromName = (name:string) => {
  const lower = name.toLowerCase()
  if (/logement|loyer|maison/.test(lower)) return 'Logement'
  if (/aliment|épicerie|restaurant|bouffe/.test(lower)) return 'Alimentation'
  if (/transport|carburant|essence/.test(lower)) return 'Transport'
  if (/santé|médecin|pharma/.test(lower)) return 'Santé'
  if (/école|éducation|université/.test(lower)) return 'Éducation'
  return 'Divers'
}

function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [summary, setSummary] = useState({total_budget:0,total_spent:0,deficit:0})
  const [alerts, setAlerts] = useState<any[]>([])
  const [token, setToken] = useState('')
  const [file, setFile] = useState<File|null>(null)
  const [selectedTid, setSelectedTid] = useState<number>(1)
  const [docs, setDocs] = useState<any[]>([])
  const [projectFile, setProjectFile] = useState<File|null>(null)
  const [selectedPid, setSelectedPid] = useState<number>(1)
  const [projectDocs, setProjectDocs] = useState<any[]>([])
  const [dark, setDark] = useState(false)
  const [search, setSearch] = useState('')
  const [globalSearch, setGlobalSearch] = useState('')
  const [tab, setTab] = useState<'dashboard'|'transactions'>('dashboard')
  const [showNewProject, setShowNewProject] = useState(false)
  const [editingProjectId, setEditingProjectId] = useState<number | null>(null)
  const [editingTxId, setEditingTxId] = useState<number | null>(null)
  const [newProject, setNewProject] = useState({name:'', category:'', budget_initial_xof:'', advance_xof:'', parent_id:null, budget_currency:'XOF', advance_currency:'XOF', start_date:'', end_date:'', funding_source:''})
  const [showNewTx, setShowNewTx] = useState(false)
  const [newTx, setNewTx] = useState({project_id:1, description:'', amount_xof:'', transaction_date:'', currency:'XOF', tags:'', transaction_type:'simple', recurrence_frequency:'', payment_method_id:null, payee_id:null, funding_source:''})
  const [newTxFile, setNewTxFile] = useState<File|null>(null)
  const [txSearch, setTxSearch] = useState('')
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null)
  const [txDateFrom, setTxDateFrom] = useState('')
  const [txDateTo, setTxDateTo] = useState('')
  const [txAmountMin, setTxAmountMin] = useState('')
  const [txAmountMax, setTxAmountMax] = useState('')
  const [txPage, setTxPage] = useState(1)
  const pageSize = 10
  const [rateInfo, setRateInfo] = useState({ipRemaining:'-', tokenRemaining:'-'})
  const [categories, setCategories] = useState<string[]>(DEFAULT_CATEGORIES)
  const [newCategory, setNewCategory] = useState('')
  const [paymentMethods, setPaymentMethods] = useState<any[]>([])
  const [payees, setPayees] = useState<any[]>([])
  const [suggestedCategory, setSuggestedCategory] = useState<string | null>(null)
  const [projectFiles, setProjectFiles] = useState<Record<number, File|null>>({})
  const [txFiles, setTxFiles] = useState<Record<number, File|null>>({})
  const [selectedProjectIds, setSelectedProjectIds] = useState<number[]>([])
  const [selectedTxIds, setSelectedTxIds] = useState<number[]>([])
  const [showArchived, setShowArchived] = useState(false)

  useEffect(()=>{
    fetch('https://api.budget.local/auth/login', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({email:'test@example.com', password:'test123'})
    }).then(r=>r.json()).then(d=>setToken(d.access_token))
  },[])

  useEffect(()=>{
    if(!token) return
    const headers = {Authorization:`Bearer ${token}`}
    const updateRate = (r:Response) => {
      setRateInfo({
        ipRemaining: r.headers.get('X-RateLimit-IP-Remaining') ?? '-',
        tokenRemaining: r.headers.get('X-RateLimit-Token-Remaining') ?? '-'
      })
    }
    fetch('https://api.budget.local/projects',{headers}).then(r=>{updateRate(r); return r.json()}).then(setProjects)
    fetch('https://api.budget.local/reports/summary',{headers}).then(r=>{updateRate(r); return r.json()}).then(setSummary)
    fetch('https://api.budget.local/reports/alerts',{headers}).then(r=> r.ok ? r.json() : {alerts:[]}).then(d=>setAlerts(d.alerts||[]))
    fetch('https://api.budget.local/transactions',{headers}).then(r=>{updateRate(r); return r.json()}).then(setTransactions)
    fetch('https://api.budget.local/payment_methods',{headers}).then(r=> r.ok ? r.json() : []).then(setPaymentMethods)
    fetch('https://api.budget.local/payees',{headers}).then(r=> r.ok ? r.json() : []).then(setPayees)
  },[token])

  const loadDocs = async (tid:number) => {
    const r = await fetch(`https://api.budget.local/transactions/${tid}/documents`,{headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setDocs(await r.json())
  }
  const loadProjectDocs = async (pid:number) => {
    const r = await fetch(`https://api.budget.local/projects/${pid}/documents`,{headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setProjectDocs(await r.json())
  }
  useEffect(()=>{ if(token) { loadDocs(selectedTid); loadProjectDocs(selectedPid) } },[token,selectedTid,selectedPid])

  const upload = async () => {
    if(!file) return
    const form = new FormData()
    form.append('file', file)
    const r = await fetch(`https://api.budget.local/transactions/${selectedTid}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
    if(r.ok){ alert('Uploadé'); loadDocs(selectedTid) } else { alert('Erreur upload') }
  }
  const uploadProject = async () => {
    if(!projectFile) return
    const form = new FormData()
    form.append('file', projectFile)
    const r = await fetch(`https://api.budget.local/projects/${selectedPid}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
    if(r.ok){ alert('Uploadé'); loadProjectDocs(selectedPid) } else { alert('Erreur upload') }
  }

  const filteredProjects = useMemo(()=> projects.filter(p=>{
    if(p.is_archived && !showArchived) return false
    const q = (search || globalSearch).toLowerCase()
    if(!q) return true
    return p.name.toLowerCase().includes(q) || (p.category||'').toLowerCase().includes(q)
  }), [projects, search, globalSearch, showArchived])
  const chartData = useMemo(()=> filteredProjects.map(p=>({name:p.name.slice(0,12), remaining:p.remaining_xof})), [filteredProjects])
  const projectSpentMap = useMemo(()=> {
    const map = new Map<number, number>()
    transactions.forEach(t=>{
      const proj = projects.find(p=>p.name===t.project)
      if(!proj) return
      map.set(proj.id, (map.get(proj.id)||0) + t.amount_xof)
    })
    return map
  }, [projects, transactions])
  const projectCumulativeSpentMap = useMemo(()=> {
    const cumulative = new Map<number, number>()
    const getChildren = (pid:number): number[] => {
      const children = projects.filter(p=>p.parent_id===pid).map(p=>p.id)
      return children.flatMap(id => [id, ...getChildren(id)])
    }
    projects.forEach(p=>{
      const direct = projectSpentMap.get(p.id) || 0
      const descendants = getChildren(p.id)
      const childrenSpent = descendants.reduce((sum,id)=> sum + (projectSpentMap.get(id)||0), 0)
      cumulative.set(p.id, direct + childrenSpent)
    })
    return cumulative
  }, [projects, projectSpentMap])
  const categoryBreakdown = useMemo(()=> {
    const map = new Map<string, {budget:number, spent:number}>()
    projects.forEach(p=>{
      const cat = p.category || 'Sans catégorie'
      const entry = map.get(cat) || {budget:0, spent:0}
      entry.budget += p.budget_initial_xof
      map.set(cat, entry)
    })
    transactions.forEach(t=>{
      const proj = projects.find(p=>p.name===t.project)
      if(!proj) return
      const cat = proj.category || 'Sans catégorie'
      const entry = map.get(cat) || {budget:0, spent:0}
      entry.spent += t.amount_xof
      map.set(cat, entry)
    })
    return Array.from(map.entries()).map(([cat, v])=>({category:cat, budget:v.budget, spent:v.spent, remaining:v.budget - v.spent}))
  }, [projects, transactions])

  const monthlyData = useMemo(()=>{
    const map = new Map<string, number>()
    transactions.forEach(t=>{
      const d = new Date(t.transaction_date)
      if(isNaN(d.getTime())) return
      const key = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`
      map.set(key, (map.get(key)||0)+t.amount_xof)
    })
    return Array.from(map.entries()).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>({month:k, spent:v}))
  }, [transactions])

  const filteredTx = useMemo(()=>{
    const q = (txSearch || globalSearch).toLowerCase()
    const min = txAmountMin ? Number(txAmountMin) : null
    const max = txAmountMax ? Number(txAmountMax) : null
    return transactions.filter(t=>{
      if(t.is_archived && !showArchived) return false
      if(selectedProjectId !== null && t.project_id !== selectedProjectId) return false
      const matches = !q || t.description.toLowerCase().includes(q) || t.project.toLowerCase().includes(q) || (Array.isArray(t.tags) && t.tags.some(tag=>tag.toLowerCase().includes(q)))
      if(!matches) return false
      if(txDateFrom && t.transaction_date < txDateFrom) return false
      if(txDateTo && t.transaction_date > txDateTo) return false
      if(min !== null && t.amount_xof < min) return false
      if(max !== null && t.amount_xof > max) return false
      return true
    })
  }, [transactions, txSearch, globalSearch, selectedProjectId, showArchived, txDateFrom, txDateTo, txAmountMin, txAmountMax])
  const pagedTx = useMemo(()=>{
    const start = (txPage-1)*pageSize
    return filteredTx.slice(start, start+pageSize)
  }, [filteredTx, txPage])

  const exportTxCsv = () => {
    const csv = 'id,description,amount_original,currency_original,amount_xof,transaction_date,project,transaction_type,recurrence_frequency,payment_method,payee,tags\n' + filteredTx.map(t=>`${t.id},"${t.description}",${t.amount_original},${t.currency_original},${t.amount_xof},${t.transaction_date},${t.project},${t.transaction_type||''},${t.recurrence_frequency||''},${t.payment_method_name||''},${t.payee_name||''},"${Array.isArray(t.tags)?t.tags.join('; '):''}"`).join('\n')
    const blob = new Blob([csv], {type:'text/csv'})
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a'); a.href=url; a.download='transactions.csv'; a.click()
  }
  const exportAccounting = () => {
    window.open(`https://api.budget.local/reports/accounting`, '_blank')
  }
  const exportAccountingXlsx = () => {
    window.open(`https://api.budget.local/reports/accounting.xlsx`, '_blank')
  }

  const statusBadge = (status:string|null) => {
    if(!status) return <span className="text-xs opacity-70">—</span>
    const map:{[k:string]:string} = {
      active:'bg-green-600', paused:'bg-yellow-600', closed:'bg-red-600'
    }
    const cls = map[status.toLowerCase()] || 'bg-slate-600'
    return <span className={`text-xs px-2 py-0.5 rounded ${cls} text-white`}>{status}</span>
  }

  return (
    <div className={dark ? 'min-h-screen bg-slate-900 text-slate-100' : 'min-h-screen bg-slate-50 text-slate-800'}>
      <header className="bg-slate-900 text-white p-4 flex justify-between items-center">
        <span className="font-semibold">Budget App</span>
        <input placeholder="Recherche globale projets / transactions / tags" title="Rechercher dans tous les projets, transactions et tags" value={globalSearch} onChange={e=>setGlobalSearch(e.target.value)} className="border rounded p-2 text-slate-800 flex-1 mx-4"/>
        <div className="flex items-center gap-4">
          <span className="text-xs opacity-80">IP: {rateInfo.ipRemaining} / Token: {rateInfo.tokenRemaining}</span>
          <button onClick={()=>setDark(!dark)} className="px-3 py-1 rounded bg-slate-700 hover:bg-slate-600">{dark ? '☀️' : '🌙'}</button>
        </div>
      </header>
      <div className="flex">
        <aside className={dark ? 'w-60 bg-slate-800 min-h-screen p-4' : 'w-60 bg-slate-200 min-h-screen p-4'}>
          <nav className="space-y-2">
            {[
              ['Dashboard','dashboard'],
              ['Transactions','transactions']
            ].map(([i,k])=>(
              <button key={i} onClick={()=>setTab(k as any)} className={`p-2 rounded w-full text-left hover:bg-slate-300 ${tab===k?'bg-slate-300 font-semibold':''}`}>{i}</button>
            ))}
          </nav>
        </aside>
        <main className="flex-1 p-6">
          {tab==='dashboard' ? (
            <>
              <h2 className="text-2xl font-bold mb-4">Dashboard</h2>
              <div className="grid grid-cols-3 gap-4 mb-6">
                {[
                  ['Total budget', summary.total_budget.toLocaleString()+' XOF'],
                  ['Total spent', summary.total_spent.toLocaleString()+' XOF'],
                  ['Déficit', summary.deficit.toLocaleString()+' XOF']
                ].map(([t,v])=>(
                  <div key={t} className={dark ? 'bg-slate-800 rounded-xl shadow p-4 border border-slate-700' : 'bg-white rounded-xl shadow p-4 border'}>
                    <div className="text-sm text-slate-500">{t}</div>
                    <div className="text-xl font-semibold">{v}</div>
                  </div>
                ))}
              </div>
              {alerts.length>0 && <div className="bg-yellow-100 border border-yellow-400 text-yellow-800 p-3 rounded mb-4"><strong>⚠️ Alertes budget</strong><ul className="text-sm mt-1">{alerts.map(a=><li key={a.project_id}>{a.name} – {a.pct}% utilisé ({a.level})</li>)}</ul></div>}
              <div className={dark ? 'bg-slate-800 rounded-xl shadow p-4 border border-slate-700 mb-6' : 'bg-white rounded-xl shadow p-4 border mb-6'}>
                <h4 className="font-semibold mb-2">Progression globale budget</h4>
                {(() => {
                  const total = summary.total_budget || 1;
                  const spent = summary.total_spent || 0;
                  const pct = Math.min(100, Math.round((spent / total) * 100));
                  return (
                    <div>
                      <div className="w-full bg-slate-300 rounded h-3 overflow-hidden">
                        <div className="h-3 bg-green-500" style={{width: `${pct}%`}}></div>
                      </div>
                      <div className="text-xs mt-1">{pct}% utilisé – {spent.toLocaleString()} XOF / {total.toLocaleString()} XOF</div>
                    </div>
                  );
                })()}
              </div>
              <div className="grid grid-cols-2 gap-4 mb-6">
                <div className={dark ? 'bg-slate-800 rounded-xl shadow p-4 border border-slate-700' : 'bg-white rounded-xl shadow p-4 border'}>
                  <h4 className="font-semibold mb-2">Restant par projet</h4>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="name" tick={{fontSize:12}} />
                        <YAxis />
                        <Tooltip />
                        <Bar dataKey="remaining" fill="#0ea5e9" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
                <div className={dark ? 'bg-slate-800 rounded-xl shadow p-4 border border-slate-700' : 'bg-white rounded-xl shadow p-4 border'}>
                  <h4 className="font-semibold mb-2">Dépenses mensuelles</h4>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={monthlyData}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="month" tick={{fontSize:12}} />
                        <YAxis />
                        <Tooltip />
                        <Line type="monotone" dataKey="spent" stroke="#f43f5e" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
              <div className={dark ? 'bg-slate-800 rounded-xl shadow p-4 border border-slate-700 mb-6' : 'bg-white rounded-xl shadow p-4 border mb-6'}>
                <h4 className="font-semibold mb-2">Breakdown par catégorie</h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className={dark ? 'bg-slate-700' : 'bg-slate-100'}>
                      <tr>
                        <th className="p-2 text-left">Catégorie</th>
                        <th className="p-2 text-left">Budget total</th>
                        <th className="p-2 text-left">Dépenses</th>
                        <th className="p-2 text-left">Restant</th>
                      </tr>
                    </thead>
                    <tbody>
                      {categoryBreakdown.map(cb=>(
                        <tr key={cb.category} className={dark ? 'border-t border-slate-700' : 'border-t'}>
                          <td className="p-2">{cb.category}</td>
                          <td className="p-2">{cb.budget.toLocaleString()} XOF</td>
                          <td className="p-2">{cb.spent.toLocaleString()} XOF</td>
                          <td className="p-2">{cb.remaining.toLocaleString()} XOF</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
              <div className="flex justify-between items-center mb-2">
                <h3 className="font-semibold">Projets</h3>
                <div className="space-x-2">
                  <button onClick={()=>setShowNewProject(s=>!s)} className="text-sm bg-slate-900 text-white px-3 py-1 rounded">{showNewProject?'Annuler':'Nouveau projet'}</button>
                  <button onClick={()=>{
                    const csv = 'id,name,category,budget,advance,remaining\n' + filteredProjects.map(p=>`${p.id},${p.name},${p.category||''},${p.budget_initial_xof},${p.advance_xof},${p.remaining_xof}`).join('\n')
                    const blob = new Blob([csv], {type:'text/csv'})
                    const url = URL.createObjectURL(blob)
                    const a = document.createElement('a'); a.href=url; a.download='projets.csv'; a.click()
                  }} className="text-sm bg-slate-900 text-white px-3 py-1 rounded">Exporter CSV</button>
                </div>
              </div>
              <input placeholder="Rechercher un projet..." value={search} onChange={e=>setSearch(e.target.value)} className="mb-3 border rounded p-2 w-full"/>
              {showNewProject && (
                <div className={dark?'bg-slate-800 p-4 rounded mb-4 border border-slate-700':'bg-white p-4 rounded mb-4 border shadow'}>
                  <div className="grid grid-cols-2 gap-2">
                    <input placeholder="Nom du projet" value={newProject.name} onChange={e=>{ const v=e.target.value; setNewProject({...newProject, name:v}); setSuggestedCategory(suggestCategoryFromName(v)) }} className="border rounded p-2"/>
                    <select value={newProject.category} onChange={e=>setNewProject({...newProject, category:e.target.value})} className="border rounded p-2">
                      <option value="">— Sélectionner catégorie —</option>
                      {categories.map(c=> <option key={c} value={c}>{c}</option>)}
                    </select>
                    {suggestedCategory && !newProject.category && (
                      <button type="button" onClick={()=>setNewProject({...newProject, category:suggestedCategory})} className="text-xs bg-slate-600 text-white px-2 py-1 rounded col-span-2">Suggestion : {suggestedCategory} — Appliquer</button>
                    )}
                    <div className="flex gap-2 col-span-2">
                      <input placeholder="Nouvelle catégorie" value={newCategory} onChange={e=>setNewCategory(e.target.value)} className="border rounded p-2 flex-1"/>
                      <button type="button" onClick={()=>{ if(newCategory.trim() && !categories.includes(newCategory.trim())){ setCategories([...categories, newCategory.trim()]); setNewProject({...newProject, category:newCategory.trim()}); setNewCategory('') } }} className="px-3 py-1 rounded bg-slate-700 text-white">Ajouter</button>
                    </div>
                    <input type="number" placeholder="Montant total du projet (ex: 500000)" title="Montant total prévu pour le projet" value={newProject.budget_initial_xof} onChange={e=>setNewProject({...newProject, budget_initial_xof:e.target.value})} className="border rounded p-2"/>
                    <select value={newProject.budget_currency} onChange={e=>setNewProject({...newProject, budget_currency:e.target.value})} className="border rounded p-2">
                      <option value="XOF">XOF</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                    <input type="number" placeholder="Montant déjà versé / avancé (ex: 100000)" title="Montant déjà reçu/avancé" value={newProject.advance_xof} onChange={e=>setNewProject({...newProject, advance_xof:e.target.value})} className="border rounded p-2"/>
                    <select value={newProject.advance_currency} onChange={e=>setNewProject({...newProject, advance_currency:e.target.value})} className="border rounded p-2">
                      <option value="XOF">XOF</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                    <input type="date" aria-label="Date de début" placeholder="Date de début" title="Date de début du projet" value={newProject.start_date} onChange={e=>setNewProject({...newProject, start_date:e.target.value})} className="border rounded p-2"/>
                    <input type="date" aria-label="Date de fin" placeholder="Date de fin" title="Date de fin du projet" value={newProject.end_date} onChange={e=>setNewProject({...newProject, end_date:e.target.value})} className="border rounded p-2"/>
                    <select value={newProject.funding_source} onChange={e=>setNewProject({...newProject, funding_source:e.target.value})} className="border rounded p-2" title="Source de financement du projet">
                      <option value="">— Source de financement —</option>
                      <option value="Salaire">Salaire</option>
                      <option value="Epargne">Épargne</option>
                      <option value="Don">Don</option>
                      <option value="Revenu extra">Revenu extra</option>
                      <option value="Autres">Autres</option>
                    </select>
                    <select value={newProject.parent_id ?? ''} onChange={e=>setNewProject({...newProject, parent_id:e.target.value ? Number(e.target.value) : null})} className="border rounded p-2">
                      <option value="">Projet parent — aucun</option>
                      {projects.filter(p=>p.id !== newProject.parent_id).map(p=> <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                  </div>
                  <p className="text-xs opacity-70 mt-2">Montant total = budget prévu • Montant déjà versé = avance déjà reçue • Dates de début/fin au format JJ/MM/AAAA</p>
                  <button onClick={async()=>{
                    const payload = {...newProject, budget_initial_xof:Number(newProject.budget_initial_xof||0), advance_xof:Number(newProject.advance_xof||0), start_date:newProject.start_date||null, end_date:newProject.end_date||null, funding_source:newProject.funding_source||null}
                    const url = editingProjectId ? `https://api.budget.local/projects/${editingProjectId}` : 'https://api.budget.local/projects'
                    const method = editingProjectId ? 'PUT' : 'POST'
                    const r = await fetch(url,{method,headers:{'Content-Type':'application/json', Authorization:`Bearer ${token}`}, body:JSON.stringify(payload)})
                    if(r.ok){ setShowNewProject(false); setEditingProjectId(null); setNewProject({name:'', category:'', budget_initial_xof:'', advance_xof:'', parent_id:null, budget_currency:'XOF', advance_currency:'XOF', start_date:'', end_date:'', funding_source:''}); fetch('https://api.budget.local/projects',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) }
                    else alert(editingProjectId ? 'Erreur modification' : 'Erreur création')
                  }} className="mt-2 bg-slate-900 text-white px-4 py-2 rounded">{editingProjectId ? 'Modifier projet' : 'Créer projet'}</button>
                </div>
              )}
              <div className="flex gap-2 items-center mb-3">
                <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/> Afficher archivés</label>
                {selectedProjectIds.length>0 && <>
                  <button onClick={async()=>{ const r=await fetch('https://api.budget.local/projects/bulk-archive',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedProjectIds, archived:true})}); if(r.ok){ setSelectedProjectIds([]); fetch('https://api.budget.local/projects',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } }} className="text-xs bg-slate-700 text-white px-2 py-1 rounded">Archiver sélection ({selectedProjectIds.length})</button>
                  <button onClick={async()=>{ if(!confirm('Supprimer la sélection ?')) return; const r=await fetch('https://api.budget.local/projects/bulk-delete',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedProjectIds})}); if(r.ok){ setSelectedProjectIds([]); fetch('https://api.budget.local/projects',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } }} className="text-xs bg-red-600 text-white px-2 py-1 rounded">Supprimer sélection</button>
                </>}
              </div>
              <ul className={dark ? 'bg-slate-800 rounded-xl shadow divide-y mb-6 border border-slate-700' : 'bg-white rounded-xl shadow divide-y mb-6'}>
                {filteredProjects.map(p=> {
                  const spent = projectCumulativeSpentMap.get(p.id) || 0
                  const budget = p.budget_initial_xof
                  const pct = budget > 0 ? Math.min(100, Math.round((spent / budget) * 100)) : 0
                  const projFile = projectFiles[p.id] || null
                  const childCount = projects.filter(pp=>pp.parent_id===p.id).length
                  return <li key={p.id} className="p-3" style={{marginLeft: p.parent_id ? '1rem' : '0'}}>
                    <div className="flex justify-between items-center mb-1">
                      <input type="checkbox" checked={selectedProjectIds.includes(p.id)} onChange={e=>setSelectedProjectIds(prev=>e.target.checked?[...prev,p.id]:prev.filter(id=>id!==p.id))} aria-label={`Sélectionner ${p.name}`} />
                      <span className="font-medium">{p.parent_id ? '↳ ' : ''}{p.name}{p.parent_id ? ` (parent ${projects.find(pp=>pp.id===p.parent_id)?.name})` : ''} {childCount>0 && <span className="text-xs bg-slate-200 px-1.5 py-0.5 rounded"> {childCount} sous-projet{childCount>1?'s':''}</span>}</span>
                      {statusBadge(p.status)}
                    </div>
                    <div className="text-xs opacity-70 mb-1">Budget {budget.toLocaleString()} XOF • Dépensé {spent.toLocaleString()} XOF • Restant {p.remaining_xof.toLocaleString()} XOF</div>
                    <div className="w-full bg-slate-300 rounded h-2 overflow-hidden">
                      <div className={pct>=80 ? 'h-2 bg-red-500' : pct>=60 ? 'h-2 bg-yellow-500' : 'h-2 bg-blue-500'} style={{width: `${pct}%`}}></div>
                    </div>
                    <div className="text-right text-xs mt-1 mb-2">{pct}% utilisé {pct>=80 && <span className="text-red-600 font-semibold">⚠️ Alerte budget proche limite</span>} {pct>=60 && pct<80 && <span className="text-yellow-600">⚠️ Budget à surveiller</span>}</div>
                    <div className="flex gap-2 items-center flex-wrap">
                      <button onClick={()=>{ setSelectedProjectId(p.id); setTxSearch(''); setTab('transactions') }} className="text-xs bg-slate-900 text-white px-2 py-1 rounded">Voir transactions</button>
                      <button onClick={()=>{ setEditingProjectId(p.id); setNewProject({name:p.name, category:p.category||'', budget_initial_xof:String(p.budget_initial_xof), advance_xof:String(p.advance_xof), parent_id:p.parent_id ?? null, budget_currency:p.budget_currency||'XOF', advance_currency:p.advance_currency||'XOF', start_date:p.start_date||'', end_date:p.end_date||'', funding_source:p.funding_source||''}); setShowNewProject(true) }} className="text-xs bg-slate-600 text-white px-2 py-1 rounded">Modifier</button>
                      <button onClick={async()=>{ if(!confirm(`Supprimer le projet « ${p.name} » ?`)) return; const r=await fetch(`https://api.budget.local/projects/${p.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ fetch('https://api.budget.local/projects',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } else alert('Erreur suppression') }} className="text-xs bg-red-600 text-white px-2 py-1 rounded">Supprimer</button>
                      <button onClick={async()=>{ const r=await fetch(`https://api.budget.local/projects/${p.id}/archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({archived:!p.is_archived})}); if(r.ok){ fetch('https://api.budget.local/projects',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } }} className="text-xs bg-yellow-600 text-white px-2 py-1 rounded">{p.is_archived ? 'Désarchiver' : 'Archiver'}</button>
                      <input type="file" onChange={e=>setProjectFiles(prev=>({...prev, [p.id]: e.target.files?.[0]||null}))} className="text-xs"/>
                      <button onClick={async()=>{ if(!projFile) return; const form=new FormData(); form.append('file', projFile); const r=await fetch(`https://api.budget.local/projects/${p.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}); if(r.ok){ alert('Document uploadé'); setProjectFiles(prev=>({...prev, [p.id]: null})) } else alert('Erreur upload') }} className="text-xs bg-slate-700 text-white px-2 py-1 rounded">Uploader doc</button>
                    </div>
                  </li>
                })}
              </ul>
            </>
          ) : (
            <>
              <h2 className="text-2xl font-bold mb-4">Transactions</h2>
              {selectedProjectId !== null && <div className="bg-blue-100 border border-blue-400 text-blue-800 p-2 rounded mb-3 text-sm">Filtré par projet : <strong>{projects.find(p=>p.id===selectedProjectId)?.name}</strong> (ID {selectedProjectId}) <button onClick={()=>setSelectedProjectId(null)} className="ml-2 px-2 py-0.5 bg-blue-700 text-white rounded">Effacer le filtre</button></div>}
              <div className="flex gap-2 mb-3 items-center flex-wrap">
                <input placeholder="Filtrer description / projet" value={txSearch} onChange={e=>setTxSearch(e.target.value)} className="border rounded p-2 flex-1 min-w-[200px]"/>
                <input type="date" value={txDateFrom} onChange={e=>setTxDateFrom(e.target.value)} className="border rounded p-2"/>
                <input type="date" value={txDateTo} onChange={e=>setTxDateTo(e.target.value)} className="border rounded p-2"/>
                <input placeholder="Montant min" type="number" value={txAmountMin} onChange={e=>setTxAmountMin(e.target.value)} className="border rounded p-2 w-32"/>
                <input placeholder="Montant max" type="number" value={txAmountMax} onChange={e=>setTxAmountMax(e.target.value)} className="border rounded p-2 w-32"/>
                <button onClick={()=>setShowNewTx(s=>!s)} className="text-sm bg-slate-900 text-white px-3 py-1 rounded">{showNewTx?'Annuler':'Nouvelle transaction'}</button>
                <button onClick={exportTxCsv} className="text-sm bg-slate-900 text-white px-3 py-1 rounded">Exporter CSV</button>
                <button onClick={exportAccounting} className="text-sm bg-slate-700 text-white px-3 py-1 rounded">Export comptable</button>
                <button onClick={exportAccountingXlsx} className="text-sm bg-slate-700 text-white px-3 py-1 rounded">Export Excel</button>
              </div>
              {showNewTx && (
                <div className={dark?'bg-slate-800 p-4 rounded mb-4 border border-slate-700':'bg-white p-4 rounded mb-4 border shadow'}>
                  <div className="grid grid-cols-2 gap-2">
                    <select value={newTx.project_id} onChange={e=>setNewTx({...newTx, project_id:Number(e.target.value)})} className="border rounded p-2">
                      {projects.map(p=> <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                    <input placeholder="Description" title="Description détaillée de la dépense ou recette" value={newTx.description} onChange={e=>setNewTx({...newTx, description:e.target.value})} className="border rounded p-2"/>
                    <input type="number" placeholder="Montant de la dépense (ex: 25000)" title="Montant de la dépense dans la devise sélectionnée. Sera enregistré en XOF pour le reporting." value={newTx.amount_xof} onChange={e=>setNewTx({...newTx, amount_xof:e.target.value})} className="border rounded p-2"/>
                    <select value={newTx.currency} title="Devise de la transaction, le montant sera converti en XOF pour le reporting" onChange={e=>setNewTx({...newTx, currency:e.target.value})} className="border rounded p-2">
                      <option value="XOF">XOF</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                    <input type="date" value={newTx.transaction_date} onChange={e=>setNewTx({...newTx, transaction_date:e.target.value})} className="border rounded p-2"/>
                    <input placeholder="Tags, séparés par virgules" title="Mots-clés pour regrouper les transactions, ex: carburant, loyer" value={newTx.tags} onChange={e=>setNewTx({...newTx, tags:e.target.value})} className="border rounded p-2"/>
                    <select value={newTx.transaction_type} onChange={e=>setNewTx({...newTx, transaction_type:e.target.value})} className="border rounded p-2">
                      <option value="simple">Simple</option>
                      <option value="recurring">Récurrente</option>
                    </select>
                    <select value={newTx.recurrence_frequency} onChange={e=>setNewTx({...newTx, recurrence_frequency:e.target.value})} className="border rounded p-2" disabled={newTx.transaction_type!=='recurring'}>
                      <option value="">— Fréquence —</option>
                      <option value="weekly">Hebdomadaire</option>
                      <option value="monthly">Mensuel</option>
                      <option value="annual">Annuel</option>
                    </select>
                    <select value={newTx.payment_method_id ?? ''} onChange={e=>setNewTx({...newTx, payment_method_id:e.target.value ? Number(e.target.value) : null})} className="border rounded p-2">
                      <option value="">— Moyen de paiement —</option>
                      {paymentMethods.map(m=> <option key={m.id} value={m.id}>{m.name}</option>)}
                    </select>
                    <select value={newTx.payee_id ?? ''} onChange={e=>setNewTx({...newTx, payee_id:e.target.value ? Number(e.target.value) : null})} className="border rounded p-2">
                      <option value="">— Contrepartie —</option>
                      {payees.map(p=> <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                    <select value={newTx.funding_source} onChange={e=>setNewTx({...newTx, funding_source:e.target.value})} className="border rounded p-2" title="Source de financement (héritée du projet si vide)">
                      <option value="">— Source financement (projet) —</option>
                      <option value="Salaire">Salaire</option>
                      <option value="Epargne">Épargne</option>
                      <option value="Don">Don</option>
                      <option value="Revenu extra">Revenu extra</option>
                      <option value="Autres">Autres</option>
                    </select>
                    <input type="file" onChange={e=>setNewTxFile(e.target.files?.[0]||null)} className="border rounded p-2 col-span-2"/>
                  </div>
                  <button onClick={async()=>{
                    const payload = {...newTx, amount_xof:Number(newTx.amount_xof||0), funding_source:newTx.funding_source||null, tags: newTx.tags ? newTx.tags.split(',').map(t=>t.trim()).filter(Boolean) : []}
                    const url = editingTxId ? `https://api.budget.local/transactions/${editingTxId}` : 'https://api.budget.local/transactions'
                    const method = editingTxId ? 'PUT' : 'POST'
                    const r = await fetch(url,{method,headers:{'Content-Type':'application/json', Authorization:`Bearer ${token}`}, body:JSON.stringify(payload)})
                    if(r.ok){
                      const created = await r.json()
                      const txId = created.id || editingTxId
                      if(newTxFile && !editingTxId){
                        const form = new FormData()
                        form.append('file', newTxFile)
                        await fetch(`https://api.budget.local/transactions/${txId}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
                      }
                      setShowNewTx(false); setEditingTxId(null)
                      setNewTx({project_id:1, description:'', amount_xof:'', transaction_date:'', currency:'XOF', tags:'', transaction_type:'simple', recurrence_frequency:'', payment_method_id:null, payee_id:null, funding_source:''})
                      setNewTxFile(null)
                      fetch('https://api.budget.local/transactions',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions)
                    } else alert(editingTxId ? 'Erreur modification' : 'Erreur création')
                  }} className="mt-2 bg-slate-900 text-white px-4 py-2 rounded">{editingTxId ? 'Modifier transaction' : 'Créer transaction'}</button>
                </div>
              )}
              <div className="flex gap-2 items-center mb-3">
                <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/> Afficher archivés</label>
                {selectedTxIds.length>0 && <>
                  <button onClick={async()=>{ const r=await fetch('https://api.budget.local/transactions/bulk-archive',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedTxIds, archived:true})}); if(r.ok){ setSelectedTxIds([]); fetch('https://api.budget.local/transactions',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="text-xs bg-slate-700 text-white px-2 py-1 rounded">Archiver sélection ({selectedTxIds.length})</button>
                  <button onClick={async()=>{ if(!confirm('Supprimer la sélection ?')) return; const r=await fetch('https://api.budget.local/transactions/bulk-delete',{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedTxIds})}); if(r.ok){ setSelectedTxIds([]); fetch('https://api.budget.local/transactions',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="text-xs bg-red-600 text-white px-2 py-1 rounded">Supprimer sélection</button>
                </>}
              </div>
              <div className={dark ? 'bg-slate-800 rounded-xl shadow border border-slate-700 overflow-x-auto' : 'bg-white rounded-xl shadow border overflow-x-auto'}>
                <table className="w-full text-sm">
                  <thead className={dark ? 'bg-slate-700' : 'bg-slate-100'}>
                    <tr>
                      <th className="p-2 text-left">ID</th>
                      <th className="p-2 text-left">Description</th>
                      <th className="p-2 text-left">Montant Orig.</th>
                      <th className="p-2 text-left">Montant XOF</th>
                      <th className="p-2 text-left">Type</th>
                      <th className="p-2 text-left">Fréquence</th>
                      <th className="p-2 text-left">Paiement</th>
                      <th className="p-2 text-left">Contrepartie</th>
                      <th className="p-2 text-left">Tags</th>
                      <th className="p-2 text-left">Date</th>
                      <th className="p-2 text-left">Projet</th>
                      <th className="p-2 text-left">Document</th>
                      <th className="p-2 text-left">Actions</th>
                      <th className="p-2 text-left"><input type="checkbox" checked={pagedTx.length>0 && pagedTx.every(t=>selectedTxIds.includes(t.id))} onChange={e=>setSelectedTxIds(prev=>e.target.checked?Array.from(new Set([...prev, ...pagedTx.map(t=>t.id)])):prev.filter(id=>!pagedTx.map(t=>t.id).includes(id)))} aria-label="Tout sélectionner"/></th>
                    </tr>
                  </thead>
                  <tbody>
                    {pagedTx.map(t=>{
                      const txFile = txFiles[t.id] || null
                      return (
                      <tr key={t.id} className={dark ? 'border-t border-slate-700' : 'border-t'}>
                        <td className="p-2">{t.id}</td>
                        <td className="p-2">{t.description}</td>
                        <td className="p-2">{t.amount_original?.toLocaleString()} <span className="inline-block bg-slate-700 text-white text-[10px] px-1.5 py-0.5 rounded">{t.currency_original}</span></td>
                        <td className="p-2">{t.amount_xof?.toLocaleString()} XOF</td>
                        <td className="p-2">{t.transaction_type}</td>
                        <td className="p-2">{t.recurrence_frequency || '-'}</td>
                        <td className="p-2">{t.payment_method_name || '-'}</td>
                        <td className="p-2">{t.payee_name || '-'}</td>
                        <td className="p-2">{Array.isArray(t.tags) ? t.tags.join(', ') : ''}</td>
                        <td className="p-2">{t.transaction_date}</td>
                        <td className="p-2">{t.project}</td>
                        <td className="p-2">
                          <input type="file" onChange={e=>setTxFiles(prev=>({...prev, [t.id]: e.target.files?.[0]||null}))} className="text-xs"/>
                          <button onClick={async()=>{ if(!txFile) return; const form=new FormData(); form.append('file', txFile); const r=await fetch(`https://api.budget.local/transactions/${t.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}); if(r.ok){ alert('Document uploadé'); setTxFiles(prev=>({...prev, [t.id]: null})) } else alert('Erreur upload') }} className="text-xs bg-slate-700 text-white px-2 py-1 rounded mt-1">Doc</button>
                        </td>
                        <td className="p-2">
                          <button onClick={()=>{ setEditingTxId(t.id); setNewTx({project_id:t.project_id||1, description:t.description, amount_xof:String(t.amount_xof), transaction_date:t.transaction_date, currency:t.currency_original||'XOF', tags:Array.isArray(t.tags)?t.tags.join(', '):'', transaction_type:t.transaction_type||'simple', recurrence_frequency:t.recurrence_frequency||'', payment_method_id:t.payment_method_id||null, payee_id:t.payee_id||null, funding_source:t.funding_source||''}); setShowNewTx(true) }} className="text-xs bg-slate-600 text-white px-2 py-1 rounded">Modifier</button>{' '}
                          <button onClick={async()=>{ if(!confirm(`Supprimer la transaction #${t.id} ?`)) return; const r=await fetch(`https://api.budget.local/transactions/${t.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ fetch('https://api.budget.local/transactions',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } else alert('Erreur suppression') }} className="text-xs bg-red-600 text-white px-2 py-1 rounded">Supprimer</button>{' '}
                          <button onClick={async()=>{ const r=await fetch(`https://api.budget.local/transactions/${t.id}/archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({archived:!t.is_archived})}); if(r.ok){ fetch('https://api.budget.local/transactions',{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="text-xs bg-yellow-600 text-white px-2 py-1 rounded">{t.is_archived ? 'Désarchiver' : 'Archiver'}</button>
                        </td>
                        <td className="p-2"><input type="checkbox" checked={selectedTxIds.includes(t.id)} onChange={e=>setSelectedTxIds(prev=>e.target.checked?[...prev,t.id]:prev.filter(id=>id!==t.id))} aria-label={`Sélectionner transaction ${t.id}`}/></td>
                      </tr>
                    )})}
                  </tbody>
                </table>
              </div>
              <div className="flex justify-between items-center mt-3">
                <span>Page {txPage} / {Math.max(1, Math.ceil(filteredTx.length/pageSize))}</span>
                <div className="space-x-2">
                  <button disabled={txPage===1} onClick={()=>setTxPage(p=>p-1)} className="px-3 py-1 rounded border">Précédent</button>
                  <button disabled={txPage>=Math.ceil(filteredTx.length/pageSize)} onClick={()=>setTxPage(p=>p+1)} className="px-3 py-1 rounded border">Suivant</button>
                </div>
              </div>
            </>
          )}
        </main>
      </div>
    </div>
  )
}

export default App
