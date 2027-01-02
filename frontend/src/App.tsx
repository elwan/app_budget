import React, { useEffect, useState, useMemo } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, LineChart, Line } from 'recharts'

// Valeur habituelle inchangée hors mode test. En mode test explicite
// (VITE_TEST_MODE=1), seul le chemin relatif '/api' (proxy interne) est
// accepté ; une configuration absente ou inattendue bloque le rendu
// au lieu de repli vers l'API habituelle.
const API_BASE: string = (() => {
  if (import.meta.env.VITE_TEST_MODE === '1') {
    if (import.meta.env.VITE_API_BASE !== '/api') {
      throw new Error("Mode test : VITE_API_BASE=/api requis (aucun repli vers l'API habituelle)")
    }
    return '/api'
  }
  // Configuration de copie partielle : ne jamais retomber silencieusement
  // sur l'API habituelle quand VITE_API_BASE est présent sans mode test.
  if (import.meta.env.VITE_API_BASE !== undefined) {
    throw new Error('Configuration de copie incomplète : VITE_TEST_MODE=1 requis avec VITE_API_BASE=/api')
  }
  return 'https://api.budget.local'
})()

type Project = {id:number; name:string; category:string|null; budget_initial_xof:number; advance_xof:number; remaining_xof:number; status:string|null; parent_id?:number|null; budget_currency?:string; advance_currency?:string; start_date?:string|null; end_date?:string|null; funding_source?:string|null; is_archived?:boolean; advance_id?:number|null; exchange_rate_used?:number|null}
type Transaction = {id:number; description:string; amount_original:number; currency_original:string; amount_xof:number; transaction_date:string; project:string; project_id?:number; tags?:string[]; transaction_type?:string; recurrence_frequency?:string; payment_method_name?:string; payee_name?:string; funding_source?:string|null; is_archived?:boolean}

const DEFAULT_CATEGORIES = ['Logement','Alimentation','Transport','Santé','Éducation','Loisirs','Vêtements','Épargne/Investissement','Factures & Abonnements','Famille/Enfants','Voyages','Divers']

const fmtXOF = (v:number) => `${Number(v||0).toLocaleString('fr-FR')} XOF`
const fmtCompact = (v:number) => `${Number(v||0).toLocaleString('fr-FR', {maximumFractionDigits:0})} XOF`
// Taux réel, non plafonné. null = budget nul / non défini.
const usageRate = (spent:number, budget:number): number | null => (!budget || budget <= 0 ? null : (spent / budget) * 100)
const usageLabel = (spent:number, budget:number) => {
  const pct = usageRate(spent, budget)
  if (pct === null) return 'Taux non défini (budget nul)'
  if (pct > 100) return `${Math.round(pct)} % utilisé — dépassement de ${Math.round(pct - 100)} points`
  if (pct >= 80) return `${Math.round(pct)} % utilisé — alerte : proche de la limite`
  if (pct >= 60) return `${Math.round(pct)} % utilisé — à surveiller`
  return `${Math.round(pct)} % utilisé`
}
const barWidth = (spent:number, budget:number) => Math.min(100, Math.max(0, usageRate(spent, budget) ?? 0))
const NAV_ITEMS: Array<[string, 'overview'|'projects'|'transactions'|'categories'|'documents'|'settings', string]> = [
  ['Vue d’ensemble', 'overview', '🏠'], ['Projets', 'projects', '📁'], ['Transactions', 'transactions', '💱'], ['Catégories', 'categories', '🏷️'], ['Documents', 'documents', '📄'], ['Réglages', 'settings', '⚙️']
]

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
  const [newProjectFile, setNewProjectFile] = useState<File|null>(null)
  const [selectedPid, setSelectedPid] = useState<number>(1)
  const [projectDocs, setProjectDocs] = useState<any[]>([])
  const [period, setPeriod] = useState<'month'|'quarter'|'year'|'all'>('all')
  const [search, setSearch] = useState('')
  const [globalSearch, setGlobalSearch] = useState('')
  const [tab, setTab] = useState<'overview'|'projects'|'transactions'|'categories'|'settings'>('overview')
  const [showNewProject, setShowNewProject] = useState(false)
  const [editingProjectId, setEditingProjectId] = useState<number | null>(null)
  const [editingTxId, setEditingTxId] = useState<number | null>(null)
  const [projectFormError, setProjectFormError] = useState('')
  const [txFormError, setTxFormError] = useState('')
  const [expenseFormError, setExpenseFormError] = useState('')
  const [newProject, setNewProject] = useState({name:'', category:'', budget_initial_xof:'', advance_xof:'', parent_id:null, budget_currency:'XOF', advance_currency:'XOF', start_date:'', end_date:'', funding_source:'', overrun_threshold_pct:'', priority:''})
  const [showNewTx, setShowNewTx] = useState(false)
  const [newTx, setNewTx] = useState({project_id:1, description:'', amount_xof:'', transaction_date:'', currency:'XOF', tags:'', transaction_type:'simple', recurrence_frequency:'', payment_method_id:null, payee_id:null, funding_source:'', is_advance:false, advance_id:null, exchange_rate:'', comment:''})
  const [newTxFile, setNewTxFile] = useState<File|null>(null)
  const [approvalId, setApprovalId] = useState<number | null>(null)
  const [approvalStatus, setApprovalStatus] = useState<string>('')
  const EXPENSE_CATEGORIES: Record<string, string[]> = {
    'Logement et charges': ['Loyer ou crédit immobilier', 'Charges', 'Eau', 'Électricité', 'Internet', 'Entretien'],
    'Alimentation': ['Courses / marché', 'Repas à l\'extérieur', 'Boissons'],
    'Transport': ['Transport en commun', 'VTC / taxi', 'Carburant', 'Entretien', 'Assurance véhicule'],
    'Santé': ['Consultations', 'Médicaments', 'Mutuelle / assurance santé'],
    'Habillement et soins': ['Vêtements', 'Chaussures', 'Hygiène', 'Coiffure'],
    'Éducation et famille': ['Scolarité', 'Fournitures', 'Garde d\'enfants', 'Soutien familial'],
    'Loisirs, culture et abonnements': ['Sorties', 'Sport', 'Streaming', 'Vacances'],
    'Dettes, frais bancaires et épargne': ['Remboursements', 'Commissions / transferts', 'Fonds d\'urgence', 'Placements'],
  }
  const [expenseForm, setExpenseForm] = useState({kind:'courante', category:'Alimentation', subcategory:'Courses / marché', label:'', store:'', expense_date:'', quantity:'', unit:'', amount_xof:'', payment_kind:'card', period:'', payment_method_id:'', payee_id:''})
  const [expenses, setExpenses] = useState<any[]>([])
  const loadExpenses = async () => {
    const h = {Authorization:`Bearer ${token}`}
    fetch(`${API_BASE}/expenses`, {headers:h}).then(r=>r.ok?r.json():[]).then(setExpenses)
  }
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
  const [pmForm, setPmForm] = useState({id:0, name:'', bank_name:'', account_number:'', card_number:''})
  const loadPaymentMethods = async () => {
    const r = await fetch(`${API_BASE}/payment_methods`, {headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setPaymentMethods(await r.json())
  }
  const [payees, setPayees] = useState<any[]>([])
  const [payeeForm, setPayeeForm] = useState({id:0, first_name:'', last_name:'', company:'', type:'personne', phone:'', email:'', address:'', account_number:'', iban:'', swift:'', mobile_money:''})
  const loadPayees = async () => {
    const r = await fetch(`${API_BASE}/payees`, {headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setPayees(await r.json())
  }
  const [suggestedCategory, setSuggestedCategory] = useState<string | null>(null)
  const [projectFiles, setProjectFiles] = useState<Record<number, File|null>>({})
  const [txFiles, setTxFiles] = useState<Record<number, File|null>>({})
  const [selectedProjectIds, setSelectedProjectIds] = useState<number[]>([])
  const [selectedTxIds, setSelectedTxIds] = useState<number[]>([])
  const [showArchived, setShowArchived] = useState(false)
  const [theme, setTheme] = useState<'light'|'dark'>('light')
  const [detailProjectId, setDetailProjectId] = useState<number | null>(null)
  const [detailTxId, setDetailTxId] = useState<number | null>(null)
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null)

  useEffect(()=>{
    fetch(`${API_BASE}/auth/login`, {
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
    fetch(`${API_BASE}/projects`,{headers}).then(r=>{updateRate(r); return r.json()}).then(setProjects)
    fetch(`${API_BASE}/reports/summary`,{headers}).then(r=>{updateRate(r); return r.json()}).then(setSummary)
    fetch(`${API_BASE}/reports/alerts`,{headers}).then(r=> r.ok ? r.json() : {alerts:[]}).then(d=>setAlerts(d.alerts||[]))
    fetch(`${API_BASE}/transactions`,{headers}).then(r=>{updateRate(r); return r.json()}).then(setTransactions)
    loadPaymentMethods()
    loadPayees()
    loadExpenses()
  },[token])

  const loadDocs = async (tid:number) => {
    const r = await fetch(`${API_BASE}/transactions/${tid}/documents`,{headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setDocs(await r.json())
  }
  const loadProjectDocs = async (pid:number) => {
    const r = await fetch(`${API_BASE}/projects/${pid}/documents`,{headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setProjectDocs(await r.json())
  }
  useEffect(()=>{ if(token) { loadDocs(selectedTid); loadProjectDocs(selectedPid) } },[token,selectedTid,selectedPid])

  const upload = async () => {
    if(!file) return
    const form = new FormData()
    form.append('file', file)
    const r = await fetch(`${API_BASE}/transactions/${selectedTid}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
    if(r.ok){ alert('Uploadé'); loadDocs(selectedTid) } else { alert('Erreur upload') }
  }
  const uploadProject = async () => {
    if(!projectFile) return
    const form = new FormData()
    form.append('file', projectFile)
    const r = await fetch(`${API_BASE}/projects/${selectedPid}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
    if(r.ok){ alert('Uploadé'); loadProjectDocs(selectedPid) } else { alert('Erreur upload') }
  }

  const fetchDocumentBlob = async (docId:number, action:'view'|'download') => {
    const r = await fetch(`${API_BASE}/documents/${docId}/${action}`, {headers:{Authorization:`Bearer ${token}`}})
    if(!r.ok) throw new Error(`document ${action} failed: ${r.status}`)
    return r.blob()
  }
  const viewDocument = async (doc:any) => {
    try {
      const blob = await fetchDocumentBlob(doc.id, 'view')
      const url = URL.createObjectURL(blob)
      window.open(url, '_blank')
      setTimeout(()=>URL.revokeObjectURL(url), 60000)
    } catch { alert('Visualisation impossible') }
  }
  const downloadDocument = async (doc:any) => {
    try {
      const blob = await fetchDocumentBlob(doc.id, 'download')
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = doc.filename || `document-${doc.id}`; a.click()
      setTimeout(()=>URL.revokeObjectURL(url), 60000)
    } catch { alert('Téléchargement impossible') }
  }
  const replaceDocument = async (doc:any, input:HTMLInputElement) => {
    const f = input.files?.[0]; if(!f) return
    const form = new FormData(); form.append('file', f)
    const r = await fetch(`${API_BASE}/documents/${doc.id}`, {method:'PUT', headers:{Authorization:`Bearer ${token}`}, body:form})
    if(r.ok){ loadDocs(selectedTid); loadProjectDocs(selectedPid) } else alert('Remplacement impossible')
    input.value = ''
  }
  const deleteDocument = async (doc:any) => {
    if(!confirm(`Supprimer le document « ${doc.filename || doc.id} » ?`)) return
    const r = await fetch(`${API_BASE}/documents/${doc.id}`, {method:'DELETE', headers:{Authorization:`Bearer ${token}`}})
    if(r.ok){ loadDocs(selectedTid); loadProjectDocs(selectedPid) } else alert('Suppression impossible')
  }
  const documentRow = (doc:any) => (
    <li key={doc.id} className="flex flex-wrap items-center gap-2 rounded border border-line bg-ivory px-3 py-2 text-sm">
      <span className="font-medium">{doc.filename || `Document ${doc.id}`}</span>
      <span className="text-muted">{doc.mime_type || ''}</span>
      <button type="button" className="rounded bg-wine px-2 py-1 text-white" onClick={()=>viewDocument(doc)}>Visualiser</button>
      <button type="button" className="rounded border border-line px-2 py-1" onClick={()=>downloadDocument(doc)}>Télécharger</button>
      <label className="rounded border border-line px-2 py-1 cursor-pointer">Remplacer
        <input type="file" className="hidden" onChange={e=>replaceDocument(doc, e.target as HTMLInputElement)} />
      </label>
      <button type="button" className="rounded bg-[#B91C1C] px-2 py-1 text-white" onClick={()=>deleteDocument(doc)}>Supprimer</button>
    </li>
  )

  const [expandedProjectId, setExpandedProjectId] = useState<number|null>(null)
  const [expandedTxId, setExpandedTxId] = useState<number|null>(null)
  const [txDocs, setTxDocs] = useState<Record<number, any[]>>({})
  const [docSearch, setDocSearch] = useState('')
  const loadTxDocs = async (tid:number) => {
    const r = await fetch(`${API_BASE}/transactions/${tid}/documents`, {headers:{Authorization:`Bearer ${token}`}})
    if(r.ok){ const data = await r.json(); setTxDocs(prev=>({...prev, [tid]: data})) }
  }
  const uploadToProject = async (pid:number, input:HTMLInputElement) => {
    const f = input.files?.[0]; if(!f) return
    const form = new FormData(); form.append('file', f)
    const r = await fetch(`${API_BASE}/projects/${pid}/document`, {method:'POST', headers:{Authorization:`Bearer ${token}`}, body:form})
    if(r.ok){ setSelectedPid(pid); loadProjectDocs(pid) } else alert('Erreur upload')
    input.value = ''
  }
  const uploadToTransaction = async (tid:number, input:HTMLInputElement) => {
    const f = input.files?.[0]; if(!f) return
    const form = new FormData(); form.append('file', f)
    const r = await fetch(`${API_BASE}/transactions/${tid}/document`, {method:'POST', headers:{Authorization:`Bearer ${token}`}, body:form})
    if(r.ok){ setSelectedTid(tid); loadTxDocs(tid) } else alert('Erreur upload')
    input.value = ''
  }

  const validateProjectForm = (f:any) => {
    if(!f.name || !String(f.name).trim()) return 'Le nom du projet est obligatoire.'
    if(!f.category || !String(f.category).trim()) return 'La catégorie est obligatoire.'
    if(!f.end_date) return 'La date de fin est obligatoire.'
    if(f.start_date && f.end_date && f.end_date <= f.start_date) return 'La date de fin doit être strictement supérieure à la date de début.'
    if(Number(f.budget_initial_xof) < 0 || Number.isNaN(Number(f.budget_initial_xof))) return 'Le montant total ne peut pas être négatif.'
    if(Number(f.advance_xof) < 0 || Number.isNaN(Number(f.advance_xof))) return 'Le montant déjà versé ne peut pas être négatif.'
    return null
  }
  const validateTxForm = (f:any) => {
    if(!f.description || !String(f.description).trim()) return 'La description est obligatoire.'
    if(!(Number(f.amount_xof) > 0)) return 'Le montant doit être strictement positif.'
    if(!f.transaction_date || Number.isNaN(Date.parse(f.transaction_date))) return 'Une date de transaction valide est requise.'
    if(f.transaction_type === 'recurring' && !f.recurrence_frequency) return 'Une fréquence est requise pour une transaction récurrente.'
    if(f.transaction_type === 'simple' && f.recurrence_frequency) return 'La fréquence doit être vide pour une transaction simple.'
    if(!f.is_advance && f.advance_id) return 'L\'avance liée doit être vide si ce n\'est pas une avance.'
    if(f.currency === 'XOF' && f.exchange_rate !== '') return 'Le taux bancaire ne s\'applique pas à XOF.'
    if(f.exchange_rate !== '' && !(Number(f.exchange_rate) > 0)) return 'Le taux bancaire doit être strictement positif.'
    return null
  }
  const validateExpenseForm = (f:any) => {
    if(!f.label || !String(f.label).trim()) return 'Le libellé est obligatoire.'
    if(!f.category || !f.subcategory) return 'Catégorie et sous-catégorie sont obligatoires.'
    if(!(Number(f.amount_xof) > 0)) return 'Le montant doit être strictement positif.'
    if(!f.expense_date || Number.isNaN(Date.parse(f.expense_date))) return 'Une date valide est requise.'
    if(Boolean(f.quantity) !== Boolean(f.unit)) return 'Quantité et unité doivent être fournies ensemble.'
    if(f.period && !/^\d{4}-\d{2}$/.test(f.period)) return 'La période doit être au format YYYY-MM.'
    if(f.period && f.expense_date && f.period !== f.expense_date.slice(0, 7)) return 'La période doit correspondre à la date de la dépense.'
    return null
  }
  const [expandedProjectIds, setExpandedProjectIds] = useState<number[]>([])
  const toggleProjectNode = (id:number) => setExpandedProjectIds(prev => prev.includes(id) ? prev.filter(x=>x!==id) : [...prev, id])
  const renderProjectNode = (p:any, depth:number): any => {
    const spent = projectCumulativeSpentMap.get(p.id) || 0
    const budget = p.budget_initial_xof
    const pct = usageRate(spent, budget)
    const children = projects.filter(pp=>pp.parent_id===p.id)
    const txs = [...transactions.filter(t=>t.project_id===p.id)].sort((a,b)=>String(b.transaction_date).localeCompare(String(a.transaction_date)))
    const expanded = expandedProjectIds.includes(p.id)
    return (
      <li key={p.id} className="rounded-b-2xl border border-line bg-card p-3 shadow-sm" style={{marginLeft: `${depth * 1.25}rem`}}>
        <div className="flex justify-between items-center mb-1 gap-2">
          <button type="button" onClick={()=>toggleProjectNode(p.id)} aria-expanded={expanded} className="flex items-center gap-2 font-medium text-left">
            <span aria-hidden="true">{expanded ? '▾' : '▸'}</span> {p.name}
          </button>
          <span className="flex items-center gap-2 shrink-0">
            {priorityBadge(p.priority)}
            {statusBadge(p.status)}
          </span>
        </div>
        <div className="flex items-center gap-2 mb-1">
          <input type="checkbox" checked={selectedProjectIds.includes(p.id)} onChange={e=>setSelectedProjectIds(prev=>e.target.checked?[...prev,p.id]:prev.filter(id=>id!==p.id))} aria-label={`Sélectionner ${p.name}`} />
          <span className="text-sm text-muted">Budget {fmtXOF(budget)} • Dépensé {fmtXOF(spent)} • Restant {fmtXOF(budget - spent)} • Avance {fmtXOF(p.advance_xof)}{p.start_date ? ` • ${p.start_date}` : ''}{p.end_date ? ` → ${p.end_date}` : ''}{p.funding_source ? ` • ${p.funding_source}` : ''}{p.is_archived ? ' • Archivé' : ''} • {txs.length} transaction(s)</span>
        </div>
        <div className="w-full bg-line rounded h-2 overflow-hidden">
          <div className={pct===null ? 'h-2 bg-line' : pct>100 ? 'h-2 bg-[#B91C1C]' : pct>=80 ? 'h-2 bg-[#B91C1C]' : pct>=60 ? 'h-2 bg-[#D97706]' : 'h-2 bg-wine'} style={{width: `${barWidth(spent, budget)}%`}} role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(barWidth(spent, budget))} aria-label={usageLabel(spent, budget)}></div>
        </div>
        <div className="mt-1 mb-2 text-sm font-medium">{usageLabel(spent, budget)}</div>
        {expanded && (
          <div className="mt-2">
            <div className="flex gap-2 items-center flex-wrap">
              <button onClick={()=>{ setDetailProjectId(p.id); setSelectedPid(p.id) }} className="text-xs bg-wine text-white px-2 py-1 rounded">Détail</button>
              <button onClick={()=>{ setSelectedProjectId(p.id); setTxSearch(''); setTab('transactions') }} className="text-xs bg-wine text-white px-2 py-1 rounded">Voir transactions</button>
              <button onClick={()=>{ setEditingProjectId(p.id); setNewProject({name:p.name, category:p.category||'', budget_initial_xof:String(p.budget_initial_xof), advance_xof:String(p.advance_xof), parent_id:p.parent_id ?? null, budget_currency:p.budget_currency||'XOF', advance_currency:p.advance_currency||'XOF', start_date:p.start_date||'', end_date:p.end_date||'', funding_source:p.funding_source||'', overrun_threshold_pct:p.overrun_threshold_pct!=null?String(p.overrun_threshold_pct):'', priority:p.priority||''}); setShowNewProject(true) }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded">Modifier</button>
              <button onClick={async()=>{ if(!confirm(`Supprimer le projet « ${p.name} » ?`)) return; const r=await fetch(`${API_BASE}/projects/${p.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ fetch(`${API_BASE}/projects`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } else alert('Erreur suppression') }} className="text-xs bg-[#B91C1C] text-white px-2 py-1 rounded">Supprimer</button>
              <button onClick={async()=>{ const r=await fetch(`${API_BASE}/projects/${p.id}/archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({archived:!p.is_archived})}); if(r.ok){ fetch(`${API_BASE}/projects`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } }} className="text-xs bg-[#92400E] text-white px-2 py-1 rounded">{p.is_archived ? 'Désarchiver' : 'Archiver'}</button>
              <input type="file" onChange={e=>setProjectFiles(prev=>({...prev, [p.id]: e.target.files?.[0]||null}))} className="text-xs" aria-label={`Document du projet ${p.name}`}/>
              <button onClick={async()=>{ const f=projectFiles[p.id]||null; if(!f) return; const form=new FormData(); form.append('file', f); const r=await fetch(`${API_BASE}/projects/${p.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}); if(r.ok){ alert('Document uploadé'); setProjectFiles(prev=>({...prev, [p.id]: null})) } else alert('Erreur upload') }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded">Uploader doc</button>
            </div>
            <h3 className="mt-4 text-sm font-semibold">Transactions de ce projet <span className="text-muted font-normal">({txs.length})</span></h3>
            {txs.length > 0 && (
              <ul className="mt-3 divide-y divide-line rounded border border-line bg-ivory">
                {txs.map(tx=>(
                  <li key={tx.id} className="flex flex-wrap items-center gap-2 px-3 py-2 text-sm">
                    <span className="font-medium">{tx.description}</span>
                    <span className="text-muted">{tx.transaction_date}</span>
                    <span className="font-semibold">{fmtXOF(tx.amount_xof)}</span>
                    <span className="text-muted">{tx.transaction_type || 'simple'}{tx.payment_method_name ? ` • ${tx.payment_method_name}` : ''}{tx.payee_name ? ` • ${tx.payee_name}` : ''}</span>
                    <input type="file" onChange={e=>setTxFiles(prev=>({...prev, [tx.id]: e.target.files?.[0]||null}))} className="ml-auto text-xs" aria-label={`Document de la transaction ${tx.description}`}/>
                    <button onClick={async()=>{ const f=txFiles[tx.id]||null; if(!f) return; const form=new FormData(); form.append('file', f); const r=await fetch(`${API_BASE}/transactions/${tx.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}); if(r.ok){ alert('Document uploadé'); setTxFiles(prev=>({...prev, [tx.id]: null})) } else alert('Erreur upload') }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded">Doc</button>
                  </li>
                ))}
              </ul>
            )}
            {children.map((child:any)=>renderProjectNode(child, depth+1))}
          </div>
        )}
      </li>
    )
  }
  const filteredProjects = useMemo(()=> projects.filter(p=>{
    if(p.is_archived && !showArchived) return false
    const q = (search || globalSearch).toLowerCase()
    if(!q) return true
    return p.name.toLowerCase().includes(q) || (p.category||'').toLowerCase().includes(q)
  }), [projects, search, globalSearch, showArchived])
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
  const chartData = useMemo(()=> filteredProjects.map(p=>({name:p.name, shortName:p.name.length>14 ? p.name.slice(0,13)+'…' : p.name, remaining:p.budget_initial_xof - (projectCumulativeSpentMap.get(p.id)||0), budget:p.budget_initial_xof})), [filteredProjects, projectCumulativeSpentMap])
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

  const periodMonthlyData = useMemo(()=>{
    if (period === 'all') return monthlyData
    const now = new Date(); const limit = period === 'month' ? 1 : period === 'quarter' ? 3 : 12
    return monthlyData.filter(d => { const [y,m] = d.month.split('-').map(Number); const diff = (now.getFullYear()-y)*12 + (now.getMonth()+1-m); return diff >= 0 && diff < limit })
  }, [monthlyData, period])
  const recentTx = useMemo(()=> [...transactions].sort((a,b)=> b.transaction_date.localeCompare(a.transaction_date)).slice(0,5), [transactions])
  const projectsToWatch = useMemo(()=> filteredProjects.map(p=>({p, spent: projectCumulativeSpentMap.get(p.id)||0})).sort((a,b)=> (usageRate(b.spent,b.p.budget_initial_xof) ?? -1) - (usageRate(a.spent,a.p.budget_initial_xof) ?? -1)).slice(0,4), [filteredProjects, projectCumulativeSpentMap])

  const detailProject = useMemo(()=> detailProjectId ? projects.find(p=>p.id===detailProjectId) || null : null, [projects, detailProjectId])
  const detailTx = useMemo(()=> detailTxId ? transactions.find(t=>t.id===detailTxId) || null : null, [transactions, detailTxId])
  const projectExpenses = useMemo(()=> detailProjectId ? transactions.filter(t=>t.project_id===detailProjectId).sort((a,b)=>b.transaction_date.localeCompare(a.transaction_date)) : [], [transactions, detailProjectId])
  const categoryTx = useMemo(()=> selectedCategory ? transactions.filter(t=>{ const proj = projects.find(p=>p.id===t.project_id) || projects.find(p=>p.name===t.project); return (proj?.category || 'Sans catégorie') === selectedCategory }) : [], [transactions, projects, selectedCategory])

  const filteredTx = useMemo(()=>{
    const q = (txSearch || globalSearch).toLowerCase()
    const min = txAmountMin ? Number(txAmountMin) : null
    const max = txAmountMax ? Number(txAmountMax) : null
    return transactions.filter(t=>{
      if(t.is_archived && !showArchived) return false
      if(selectedProjectId !== null && t.project_id !== selectedProjectId) return false
      if(selectedCategory !== null){ const proj = projects.find(p=>p.id===t.project_id) || projects.find(p=>p.name===t.project); if((proj?.category || 'Sans catégorie') !== selectedCategory) return false }
      const matches = !q || t.description.toLowerCase().includes(q) || t.project.toLowerCase().includes(q) || (Array.isArray(t.tags) && t.tags.some(tag=>tag.toLowerCase().includes(q)))
      if(!matches) return false
      if(txDateFrom && t.transaction_date < txDateFrom) return false
      if(txDateTo && t.transaction_date > txDateTo) return false
      if(min !== null && t.amount_xof < min) return false
      if(max !== null && t.amount_xof > max) return false
      return true
    })
  }, [transactions, projects, txSearch, globalSearch, selectedProjectId, selectedCategory, showArchived, txDateFrom, txDateTo, txAmountMin, txAmountMax])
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
    window.open(`${API_BASE}/reports/accounting`, '_blank')
  }
  const exportAccountingXlsx = () => {
    window.open(`${API_BASE}/reports/accounting.xlsx`, '_blank')
  }

  const statusBadge = (status:string|null) => {
    if(!status) return <span className="text-xs opacity-70">—</span>
    const labels:{[k:string]:string} = { active:'Actif', paused:'Suspendu', closed:'Clôturé' }
    const map:{[k:string]:string} = {
      active:'bg-[#2F6B4F]', paused:'bg-[#92400E]', closed:'bg-[#B91C1C]'
    }
    const cls = map[status.toLowerCase()] || 'bg-wine-soft'
    return <span className={`text-xs px-2 py-0.5 rounded ${cls} text-white`}>{labels[status.toLowerCase()] || status}</span>
  }

  const priorityBadge = (priority:string|null|undefined) => {
    const map:{[k:string]:{cls:string; label:string}} = {
      haute:{cls:'bg-[#B91C1C]', label:'Priorité haute'},
      moyenne:{cls:'bg-[#92400E]', label:'Priorité moyenne'},
      faible:{cls:'bg-[#2F6B4F]', label:'Priorité faible'},
    }
    const entry = priority ? map[priority.toLowerCase()] : undefined
    return entry ? <span className={`text-xs px-2 py-0.5 rounded ${entry.cls} text-white`} aria-label={entry.label}>{entry.label}</span> : null
  }

  const openAdd = () => { setTab('transactions'); setShowNewTx(true) }
  const remainingGlobal = summary.total_budget - summary.total_spent
  return (
    <div data-theme={theme} className="min-h-screen bg-paper text-ink pb-20 lg:pb-8">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:bg-wine focus:text-white px-3 py-2 rounded">Aller au contenu</a>
      <header className="sticky top-0 z-40 border-b border-line bg-ivory/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-3 lg:px-6">
          <span className="text-lg font-bold tracking-tight">💰 Budget App</span>
          <label className="sr-only" htmlFor="global-search">Recherche globale</label>
          <input id="global-search" placeholder="Recherche globale : projets, transactions, tags…" title="Rechercher dans tous les projets, transactions et tags" value={globalSearch} onChange={e=>setGlobalSearch(e.target.value)} className="min-w-0 flex-1 rounded-lg border border-line bg-card px-3 py-2 text-ink placeholder:text-muted"/>
          <label className="sr-only" htmlFor="period">Période</label>
          <select id="period" value={period} onChange={e=>setPeriod(e.target.value as any)} className="rounded-lg border border-line bg-card px-3 py-2">
            <option value="month">Ce mois</option><option value="quarter">3 mois</option><option value="year">12 mois</option><option value="all">Tout</option>
          </select>
          <span className="hidden text-xs text-muted xl:block">Limite IP : {rateInfo.ipRemaining} · Token : {rateInfo.tokenRemaining}</span>
          <button type="button" onClick={openAdd} className="rounded-lg bg-wine px-4 py-2 font-semibold text-white">+ Dépense</button>
        </div>
      </header>
      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-5 lg:px-6">
        <aside className="hidden w-56 shrink-0 lg:block" aria-label="Navigation principale">
          <nav className="sticky top-20 space-y-1 rounded-2xl border border-line bg-card p-3" aria-label="Navigation principale">
            {NAV_ITEMS.map(([label, key, icon]) => (
              <button key={key} type="button" aria-current={tab===key ? 'page' : undefined} onClick={()=>setTab(key)} className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left font-medium ${tab===key ? 'bg-wine text-white' : 'text-muted hover:bg-card2'}`}>
                <span aria-hidden="true">{icon}</span>{label}
              </button>
            ))}
            <p className="px-3 pt-3 text-xs leading-relaxed text-muted">Les synthèses sont séparées des listes. Les actions Modifier, Supprimer et Archiver restent disponibles dans chaque liste.</p>
          </nav>
        </aside>
        <main id="main" className="min-w-0 flex-1" tabIndex={-1}>
          {tab==='overview' ? (
            <>
              <h1 className="text-2xl font-bold sm:text-3xl">Vue d’ensemble</h1>
              <p className="mt-1 text-sm text-muted">Synthèse d’abord, détails ensuite. Les pourcentages sont réels, même au-delà de 100 %.</p>
              <section aria-label="Synthèse budget" className="mt-5 grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3">
                <article className="order-first rounded-2xl border border-wine/30 bg-saffron bg-card p-4 sm:col-span-2 lg:col-span-1">
                  <p className="text-sm text-muted">Restant global</p>
                  <p className="mt-1 text-2xl font-bold sm:text-3xl">{fmtXOF(remainingGlobal)}</p>
                  <p className="mt-1 text-sm text-muted">{remainingGlobal < 0 ? 'Dépassement global' : 'Solde restant sur l’ensemble des projets'}</p>
                </article>
                <article className="rounded-2xl border border-line bg-card p-4">
                  <p className="text-sm text-muted">Budget total</p>
                  <p className="mt-1 text-2xl font-bold">{fmtXOF(summary.total_budget)}</p>
                  <p className="mt-1 text-sm text-muted">Montants prévus</p>
                </article>
                <article className="rounded-2xl border border-line bg-card p-4">
                  <p className="text-sm text-muted">Dépensé</p>
                  <p className="mt-1 text-2xl font-bold">{fmtXOF(summary.total_spent)}</p>
                  <p className="mt-1 text-sm text-muted">Total des transactions</p>
                </article>
              </section>
              {alerts.length>0 && <div role="alert" className="mt-4 rounded-2xl border border-claydeep bg-clay p-4 text-ink"><strong>⚠️ Alertes budget</strong><ul className="mt-1 space-y-1 text-sm">{alerts.map(a=><li key={a.project_id}><button type="button" onClick={()=>{ setSelectedProjectId(a.project_id); setTxSearch(''); setTab('transactions') }} className="font-medium underline decoration-claydeep underline-offset-4">{a.name} – {a.pct}% utilisé ({a.level}) — voir le détail</button></li>)}</ul></div>}
              <section aria-labelledby="global-progress" className="mt-4 rounded-2xl border border-line bg-card p-4">
                <h2 id="global-progress" className="font-semibold">Utilisation du budget</h2>
                <div className="mt-3 h-3 overflow-hidden rounded-full bg-line" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(barWidth(summary.total_spent, summary.total_budget))} aria-label={usageLabel(summary.total_spent, summary.total_budget)}>
                  <div className={`h-3 ${usageRate(summary.total_spent, summary.total_budget)===null ? 'bg-line' : usageRate(summary.total_spent, summary.total_budget)!>80 ? 'bg-[#B91C1C]' : usageRate(summary.total_spent, summary.total_budget)!>=60 ? 'bg-[#D97706]' : 'bg-wine'}`} style={{width: `${barWidth(summary.total_spent, summary.total_budget)}%`}} />
                </div>
                <p className="mt-2 text-sm font-medium">{usageLabel(summary.total_spent, summary.total_budget)} — {fmtXOF(summary.total_spent)} dépensé sur {fmtXOF(summary.total_budget)} de budget.</p>
                <p className="text-sm text-muted">Écart : {fmtXOF(remainingGlobal)} {remainingGlobal < 0 ? '(dépassement)' : '(restant)'}. La barre est plafonnée visuellement à 100 %, le texte affiche toujours le taux réel.</p>
              </section>
              <section aria-label="Graphiques" className="mt-4 grid gap-4 lg:grid-cols-2">
                <article className="rounded-2xl border border-line bg-card p-4">
                  <h2 className="font-semibold">Restant par projet (XOF)</h2>
                  <p className="text-sm text-muted">Budget moins dépenses cumulées (sous-projets inclus).</p>
                  {chartData.length===0 ? <p className="mt-6 text-muted">Aucun projet à afficher.</p> : (
                    <div className="mt-3 h-64" role="img" aria-label={`Graphique à barres du restant par projet en francs CFA. ${chartData.map(d=>`${d.name} : ${fmtXOF(d.remaining)}`).join('. ')}`}>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartData} margin={{top:10, right:12, left:8, bottom:8}}>
                          <CartesianGrid stroke="#E3D8C8" strokeDasharray="3 3" />
                          <XAxis dataKey="shortName" tick={{fontSize:12, fill:'#5B4A3F'}} interval={0} angle={-18} textAnchor="end" height={48} />
                          <YAxis tickFormatter={(v:number)=>fmtCompact(v)} tick={{fontSize:12, fill:'#5B4A3F'}} width={78} />
                          <Tooltip formatter={(value:any)=>[fmtXOF(Number(value)), 'Restant']} labelFormatter={(label:any)=>chartData.find(d=>d.shortName===label)?.name ?? label} />
                          <Bar dataKey="remaining" name="Restant (XOF)" fill="#68263B" radius={[6,6,0,0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                </article>
                <article className="rounded-2xl border border-line bg-card p-4">
                  <h2 className="font-semibold">Dépenses mensuelles (XOF)</h2>
                  <p className="text-sm text-muted">Période sélectionnée : {period==='month' ? 'ce mois' : period==='quarter' ? '3 mois' : period==='year' ? '12 mois' : 'tout l’historique'}.</p>
                  {periodMonthlyData.length===0 ? <p className="mt-6 text-muted">Aucune dépense sur la période sélectionnée.</p> : (
                    <div className="mt-3 h-64" role="img" aria-label={`Graphique des dépenses mensuelles en francs CFA. ${periodMonthlyData.map(d=>`${d.month} : ${fmtXOF(d.spent)}`).join('. ')}`}>
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={periodMonthlyData} margin={{top:10, right:12, left:8, bottom:8}}>
                          <CartesianGrid stroke="#E3D8C8" strokeDasharray="3 3" />
                          <XAxis dataKey="month" tick={{fontSize:12, fill:'#5B4A3F'}} />
                          <YAxis tickFormatter={(v:number)=>fmtCompact(v)} tick={{fontSize:12, fill:'#5B4A3F'}} width={78} />
                          <Tooltip formatter={(value:any)=>[fmtXOF(Number(value)), 'Dépensé']} labelFormatter={(label:any)=>`Mois ${label}`} />
                          <Line type="monotone" dataKey="spent" name="Dépensé (XOF)" stroke="#68263B" strokeWidth={3} dot={{r:4, fill:'#68263B'}} activeDot={{r:6}} connectNulls />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  )}
                  {periodMonthlyData.length===1 && <p className="mt-2 text-sm text-muted">Un seul mois disponible : le point indique le montant de {periodMonthlyData[0].month} ({fmtXOF(periodMonthlyData[0].spent)}).</p>}
                </article>
              </section>

              <section aria-labelledby="overview-categories-title" className="mt-6">
                <div className="mb-3 flex items-end justify-between gap-3">
                  <h2 id="overview-categories-title" className="text-lg font-semibold">Catégories</h2>
                  <button type="button" onClick={()=>setTab('categories')} className="text-sm font-medium text-wine underline underline-offset-4">Voir toutes les catégories</button>
                </div>
                {categoryBreakdown.length===0 ? <p className="rounded-2xl border border-line bg-card p-4 text-muted">Aucune catégorie pour le moment.</p> : (
                  <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                    {categoryBreakdown.slice(0,6).map(cb=>(
                      <article key={cb.category} className="rounded-2xl border border-line bg-card p-4">
                        <h3 className="font-semibold">{cb.category}</h3>
                        <p className="mt-1 text-sm text-muted">Budget {fmtXOF(cb.budget)} · Dépensé {fmtXOF(cb.spent)} · Restant {fmtXOF(cb.remaining)}</p>
                        <p className="mt-2 text-sm font-medium">{usageLabel(cb.spent, cb.budget)}</p>
                        <div className="mt-2 h-2 overflow-hidden rounded bg-line" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(barWidth(cb.spent, cb.budget))} aria-label={usageLabel(cb.spent, cb.budget)}>
                          <div className={usageRate(cb.spent, cb.budget)===null ? 'h-2 bg-line' : usageRate(cb.spent, cb.budget)!>80 ? 'h-2 bg-[#B91C1C]' : usageRate(cb.spent, cb.budget)!>=60 ? 'h-2 bg-[#D97706]' : 'h-2 bg-wine'} style={{width: `${barWidth(cb.spent, cb.budget)}%`}} />
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </section>
              <section aria-labelledby="watch-title" className="mt-6">
                <h2 id="watch-title" className="mb-3 text-lg font-semibold">Projets à suivre</h2>
                {projectsToWatch.length===0 ? <p className="rounded-2xl border border-line bg-card p-4 text-muted">Aucun projet pour le moment. Créez un premier projet depuis l’onglet Projets.</p> : (
                  <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    {projectsToWatch.map(({p, spent}) => (
                      <article key={p.id} className="rounded-2xl border border-line bg-card p-4">
                        <h3 className="font-semibold">{p.name}</h3>
                        <p className="mt-1 text-sm text-muted">{p.is_archived ? 'Archivé · ' : ''}Budget {fmtXOF(p.budget_initial_xof)} · Dépensé {fmtXOF(spent)}</p>
                        <p className="mt-2 text-sm font-medium">{usageLabel(spent, p.budget_initial_xof)}</p>
                        <div className="mt-2 h-2 overflow-hidden rounded bg-line" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(barWidth(spent, p.budget_initial_xof))} aria-label={`Utilisation du budget pour ${p.name}`}>
                          <div className={`h-2 ${usageRate(spent,p.budget_initial_xof)===null ? 'bg-line' : usageRate(spent,p.budget_initial_xof)!>100 ? 'bg-[#B91C1C]' : usageRate(spent,p.budget_initial_xof)!>=80 ? 'bg-[#B91C1C]' : usageRate(spent,p.budget_initial_xof)!>=60 ? 'bg-[#D97706]' : 'bg-wine'}`} style={{width: `${barWidth(spent, p.budget_initial_xof)}%`}} />
                        </div>
                        <button type="button" onClick={()=>{ setSelectedProjectId(p.id); setTxSearch(''); setTab('transactions') }} className="mt-3 rounded-lg bg-wine px-3 py-2 text-sm font-medium text-white">Voir les transactions</button>
                      </article>
                    ))}
                  </div>
                )}
              </section>
              <section aria-labelledby="recent-title" className="mt-6">
                <h2 id="recent-title" className="mb-3 text-lg font-semibold">Transactions récentes</h2>
                {recentTx.length===0 ? <p className="rounded-2xl border border-line bg-card p-4 text-muted">Aucune transaction enregistrée.</p> : (
                  <ul className="divide-y divide-line rounded-2xl border border-line bg-card">
                    {recentTx.map(t=>(
                      <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                        <span><strong>{t.description}</strong> <span className="text-muted">· {t.project} · {t.transaction_date}</span></span>
                        <span className="font-semibold">{fmtXOF(t.amount_xof)} <span className="text-xs font-normal text-muted">({t.amount_original} {t.currency_original})</span></span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          ) : tab==='projects' ? (
            <>
              <h1 className="text-2xl font-bold sm:text-3xl">Projets</h1>
              <p className="mt-1 text-sm text-muted">Hiérarchie, budgets, dates, sources de financement et documents.</p>
              <div className="mt-5">
              <div className="flex justify-between items-center mb-2">
                <h3 className="font-semibold">Projets</h3>
                <div className="space-x-2">
                  <button onClick={()=>setShowNewProject(s=>!s)} className="text-sm bg-wine text-white px-3 py-1 rounded">{showNewProject?'Annuler':'Nouveau projet'}</button>
                  <button onClick={()=>{
                    const csv = 'id,name,category,budget,advance,remaining\n' + filteredProjects.map(p=>`${p.id},${p.name},${p.category||''},${p.budget_initial_xof},${p.advance_xof},${p.remaining_xof}`).join('\n')
                    const blob = new Blob([csv], {type:'text/csv'})
                    const url = URL.createObjectURL(blob)
                    const a = document.createElement('a'); a.href=url; a.download='projets.csv'; a.click()
                  }} className="text-sm bg-wine text-white px-3 py-1 rounded">Exporter CSV</button>
                </div>
              </div>
              <input placeholder="Rechercher un projet..." value={search} onChange={e=>setSearch(e.target.value)} className="mb-3 border rounded p-2 w-full"/>
              {showNewProject && (
                <div className={'rounded-2xl border border-line bg-card p-4 mb-4'}>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <input placeholder="Nom du projet *" aria-label="Nom du projet" required value={newProject.name} onChange={e=>{ const v=e.target.value; setNewProject({...newProject, name:v}); setSuggestedCategory(suggestCategoryFromName(v)) }} className="border rounded p-2"/>
                    <select aria-label="Catégorie du projet" required value={newProject.category} onChange={e=>setNewProject({...newProject, category:e.target.value})} className="border rounded p-2">
                      <option value="">— Sélectionner catégorie —</option>
                      {categories.map(c=> <option key={c} value={c}>{c}</option>)}
                    </select>
                    {suggestedCategory && !newProject.category && (
                      <button type="button" onClick={()=>setNewProject({...newProject, category:suggestedCategory})} className="text-xs bg-wine-soft text-white px-2 py-1 rounded col-span-2">Suggestion : {suggestedCategory} — Appliquer</button>
                    )}
                    <div className="flex gap-2 col-span-2">
                      <input placeholder="Nouvelle catégorie" value={newCategory} onChange={e=>setNewCategory(e.target.value)} className="border rounded p-2 flex-1"/>
                      <button type="button" onClick={()=>{ if(newCategory.trim() && !categories.includes(newCategory.trim())){ setCategories([...categories, newCategory.trim()]); setNewProject({...newProject, category:newCategory.trim()}); setNewCategory('') } }} className="px-3 py-1 rounded bg-wine text-white">Ajouter</button>
                    </div>
                    <input type="number" min="0" step="0.01" aria-label="Montant total du projet" placeholder="Montant total du projet (ex: 500000)" title="Montant total prévu pour le projet" value={newProject.budget_initial_xof} onChange={e=>setNewProject({...newProject, budget_initial_xof:e.target.value})} className="border rounded p-2"/>
                    <select value={newProject.budget_currency} onChange={e=>setNewProject({...newProject, budget_currency:e.target.value})} className="border rounded p-2">
                      <option value="XOF">XOF</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                    <input type="number" min="0" step="0.01" aria-label="Montant déjà versé" placeholder="Montant déjà versé / avancé (ex: 100000)" title="Montant déjà reçu/avancé" value={newProject.advance_xof} onChange={e=>setNewProject({...newProject, advance_xof:e.target.value})} className="border rounded p-2"/>
                    <select value={newProject.advance_currency} onChange={e=>setNewProject({...newProject, advance_currency:e.target.value})} className="border rounded p-2">
                      <option value="XOF">XOF</option>
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                    <input type="date" aria-label="Date de début" placeholder="Date de début" title="Date de début du projet" value={newProject.start_date} onChange={e=>setNewProject({...newProject, start_date:e.target.value})} className="border rounded p-2"/>
                    <input type="date" aria-label="Date de fin" required placeholder="Date de fin" title="Date de fin du projet" value={newProject.end_date} onChange={e=>setNewProject({...newProject, end_date:e.target.value})} className="border rounded p-2"/>
                    <select value={newProject.funding_source} onChange={e=>setNewProject({...newProject, funding_source:e.target.value})} className="border rounded p-2" title="Source de financement du projet">
                      <option value="">— Source de financement —</option>
                      <option value="Salaire">Salaire</option>
                      <option value="Epargne">Épargne</option>
                      <option value="Don">Don</option>
                      <option value="Revenu extra">Revenu extra</option>
                      <option value="Autres">Autres</option>
                    </select>
                    <label className="col-span-2 flex items-center gap-2 text-sm">Seuil de dépassement (%)
                      <select value={newProject.overrun_threshold_pct} onChange={e=>setNewProject({...newProject, overrun_threshold_pct:e.target.value})} className="border rounded p-2" aria-label="Seuil de dépassement du projet">
                        <option value="">Global (défaut 10 %)</option><option value="5">5 %</option><option value="10">10 %</option><option value="15">15 %</option><option value="20">20 %</option>
                      </select>
                    </label>
                    <select aria-label="Priorité du projet" value={newProject.priority} onChange={e=>setNewProject({...newProject, priority:e.target.value})} className="border rounded p-2"><option value="">Priorité — aucune</option><option value="haute">Haute</option><option value="moyenne">Moyenne</option><option value="faible">Faible</option></select>
                    <select value={newProject.parent_id ?? ''} onChange={e=>setNewProject({...newProject, parent_id:e.target.value ? Number(e.target.value) : null})} className="border rounded p-2">
                      <option value="">Projet parent — aucun</option>
                      {projects.filter(p=>p.id !== newProject.parent_id).map(p=> <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                    <label className="col-span-2 flex min-h-11 items-center gap-2 text-sm">Document (optionnel) <input type="file" onChange={e=>setNewProjectFile(e.target.files?.[0]||null)} aria-label="Document du projet" className="text-xs"/></label>
                  </div>
                  <p className="text-xs opacity-70 mt-2">* Champs obligatoires : nom, catégorie et date de fin. La date de fin doit être strictement supérieure à la date de début. Montants négatifs refusés. Montant total = budget prévu • Montant déjà versé = avance déjà reçue • Dates de début/fin au format JJ/MM/AAAA</p>
                  {projectFormError && <p role="alert" className="mt-2 text-sm font-medium text-[#B91C1C]">{projectFormError}</p>}
                  <button onClick={async()=>{
                    const formError = validateProjectForm(newProject)
                    if(formError){ setProjectFormError(formError); return }
                    setProjectFormError('')
                    const payload = {...newProject, budget_initial_xof:Number(newProject.budget_initial_xof||0), advance_xof:Number(newProject.advance_xof||0), start_date:newProject.start_date||null, end_date:newProject.end_date||null, funding_source:newProject.funding_source||null, overrun_threshold_pct:newProject.overrun_threshold_pct!==''?Number(newProject.overrun_threshold_pct):null, priority:newProject.priority||null}
                    const url = editingProjectId ? `${API_BASE}/projects/${editingProjectId}` : `${API_BASE}/projects`
                    const method = editingProjectId ? 'PUT' : 'POST'
                    const r = await fetch(url,{method,headers:{'Content-Type':'application/json', Authorization:`Bearer ${token}`}, body:JSON.stringify(payload)})
                    if(r.ok){ const created=await r.json(); if(newProjectFile && !editingProjectId){ const form=new FormData(); form.append('file', newProjectFile); await fetch(`${API_BASE}/projects/${created.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}) } setNewProjectFile(null); setShowNewProject(false); setEditingProjectId(null); setNewProject({name:'', category:'', budget_initial_xof:'', advance_xof:'', parent_id:null, budget_currency:'XOF', advance_currency:'XOF', start_date:'', end_date:'', funding_source:'', overrun_threshold_pct:'', priority:''}); fetch(`${API_BASE}/projects`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) }
                    else alert(editingProjectId ? 'Erreur modification' : 'Erreur création')
                  }} className="mt-2 bg-wine text-white px-4 py-2 rounded">{editingProjectId ? 'Modifier projet' : 'Créer projet'}</button>
                </div>
              )}
              <div className="flex gap-2 items-center mb-3">
                <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/> Afficher archivés</label>
                {selectedProjectIds.length>0 && <>
                  <button onClick={async()=>{ const r=await fetch(`${API_BASE}/projects/bulk-archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedProjectIds, archived:true})}); if(r.ok){ setSelectedProjectIds([]); fetch(`${API_BASE}/projects`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded">Archiver sélection ({selectedProjectIds.length})</button>
                  <button onClick={async()=>{ if(!confirm('Supprimer la sélection ?')) return; const r=await fetch(`${API_BASE}/projects/bulk-delete`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedProjectIds})}); if(r.ok){ setSelectedProjectIds([]); fetch(`${API_BASE}/projects`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setProjects) } }} className="text-xs bg-[#B91C1C] text-white px-2 py-1 rounded">Supprimer sélection</button>
                </>}
              </div>
              {detailProject && (
                <section aria-labelledby="detail-project-title" className="mb-6 rounded-2xl border border-wine/30 bg-saffron/50 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 id="detail-project-title" className="text-xl font-bold">{detailProject.name}</h2>
                      <p className="text-sm text-muted">{detailProject.category || 'Sans catégorie'} · Statut : {detailProject.status || '—'}{detailProject.is_archived ? ' · Archivé' : ''}{detailProject.parent_id ? ` · Parent : ${projects.find(pp=>pp.id===detailProject.parent_id)?.name || detailProject.parent_id}` : ' · Projet principal'}{detailProject.start_date ? ` · ${detailProject.start_date}` : ''}{detailProject.end_date ? ` → ${detailProject.end_date}` : ''}{detailProject.funding_source ? ` · Source : ${detailProject.funding_source}` : ''}</p>
                    </div>
                    <button type="button" onClick={()=>setDetailProjectId(null)} aria-label="Fermer le détail du projet" className="rounded-lg border border-line bg-card px-3 py-2">✕ Fermer</button>
                  </div>
                  <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div><dt className="text-sm text-muted">Budget</dt><dd className="font-semibold">{fmtXOF(detailProject.budget_initial_xof)}</dd></div>
                    <div><dt className="text-sm text-muted">Dépensé (projet uniquement)</dt><dd className="font-semibold">{fmtXOF(projectExpenses.reduce((s,t)=>s+t.amount_xof,0))}</dd></div>
                    <div><dt className="text-sm text-muted">Décaissement (avancement provisoire)</dt><dd className="font-semibold">{fmtXOF(projectExpenses.reduce((s,t)=>s+t.amount_xof,0))}</dd></div>
                    <div><dt className="text-sm text-muted">Dépensé cumulé (sous-projets)</dt><dd className="font-semibold">{fmtXOF(projectCumulativeSpentMap.get(detailProject.id)||0)}</dd></div>
                    <div><dt className="text-sm text-muted">Restant</dt><dd className="font-semibold">{fmtXOF(detailProject.budget_initial_xof - (projectCumulativeSpentMap.get(detailProject.id)||0))}</dd></div>
                  </dl>
                  <p className="mt-2 text-sm font-medium">{usageLabel(projectCumulativeSpentMap.get(detailProject.id)||0, detailProject.budget_initial_xof)}</p>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button type="button" onClick={()=>{ setSelectedProjectId(detailProject.id); setTxSearch(''); setTab('transactions') }} className="rounded-lg bg-wine px-3 py-2 font-medium text-white">Voir toutes les transactions du projet</button>
                    <button type="button" onClick={()=>{ setEditingProjectId(detailProject.id); setNewProject({name:detailProject.name, category:detailProject.category||'', budget_initial_xof:String(detailProject.budget_initial_xof), advance_xof:String(detailProject.advance_xof), parent_id:detailProject.parent_id ?? null, budget_currency:detailProject.budget_currency||'XOF', advance_currency:detailProject.advance_currency||'XOF', start_date:detailProject.start_date||'', end_date:detailProject.end_date||'', funding_source:detailProject.funding_source||'', overrun_threshold_pct:detailProject.overrun_threshold_pct!=null?String(detailProject.overrun_threshold_pct):'', priority:detailProject.priority||''}); setShowNewProject(true) }} className="rounded-lg border border-line bg-card px-3 py-2">Modifier</button>
                  </div>
                  <h3 className="mt-5 font-semibold">Dépenses de ce projet ({projectExpenses.length})</h3>
                  {projectExpenses.length===0 ? <p className="mt-2 text-sm text-muted">Aucune dépense pour ce projet.</p> : (
                    <ul className="mt-2 divide-y divide-line rounded-xl border border-line bg-card">
                      {projectExpenses.map(t=>(
                        <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                          <span><strong>{t.description}</strong> · {t.transaction_date} · {t.amount_original} {t.currency_original}</span>
                          <span className="font-semibold">{fmtXOF(t.amount_xof)}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="mt-3 text-sm text-muted">Documents du projet : {selectedPid===detailProject.id ? projectDocs.length : 0} document(s) chargé(s) — utilisez « Uploader doc » sur la fiche du projet ci-dessous.</p>
                </section>
              )}
              <div className="mb-3 flex items-center gap-2">
                <button type="button" className="text-xs border border-line px-2 py-1 rounded" onClick={()=>setExpandedProjectIds(projects.map(p=>p.id))}>Tout déplier</button>
                <button type="button" className="text-xs border border-line px-2 py-1 rounded" onClick={()=>setExpandedProjectIds([])}>Tout replier</button>
                <span className="text-xs text-muted">Projet → transactions (et sous-projets)</span>
              </div>
              {filteredProjects.length===0 && <p className="mb-6 rounded-2xl border border-line bg-card p-4 text-muted">Aucun projet ne correspond. Essayez une autre recherche ou créez un projet.</p>}
              <ul className='mb-6 grid gap-3'>
                {projects.filter(p=>!p.parent_id || !projects.some(pp=>pp.id===p.parent_id)).filter(p=>!search || p.name.toLowerCase().includes(search.toLowerCase()) || projects.some(pp=>pp.parent_id===p.id && pp.name.toLowerCase().includes(search.toLowerCase()))).map(p=>renderProjectNode(p, 0))}
              </ul>
              </div>
            </>
          ) : tab==='categories' ? (
            <>
              <h1 className="text-2xl font-bold sm:text-3xl">Catégories</h1>
              <p className="mt-1 text-sm text-muted">Synthèse par catégorie, distincte des listes de projets et de transactions.</p>
              <div className="mt-5 flex flex-wrap gap-2 rounded-2xl border border-line bg-card p-4">
                <label className="sr-only" htmlFor="new-category">Nouvelle catégorie</label>
                <input id="new-category" placeholder="Nouvelle catégorie" value={newCategory} onChange={e=>setNewCategory(e.target.value)} className="min-w-0 flex-1 rounded-lg border border-line bg-ivory px-3 py-2 text-ink"/>
                <button type="button" onClick={()=>{ if(newCategory.trim() && !categories.includes(newCategory.trim())){ setCategories([...categories, newCategory.trim()]); setNewCategory('') } }} className="rounded-lg bg-wine px-4 py-2 font-medium text-white">Ajouter la catégorie</button>
              </div>
              {categoryBreakdown.length===0 ? <p className="mt-5 rounded-2xl border border-line bg-card p-4 text-muted">Aucune catégorie à afficher.</p> : (
                <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {categoryBreakdown.map(cb=>{
                    const pct = usageRate(cb.spent, cb.budget)
                    return (
                      <article key={cb.category} className="rounded-2xl border border-line bg-card p-4">
                        <h3 className="font-semibold">{cb.category}</h3>
                        <dl className="mt-2 grid grid-cols-3 gap-2 text-sm">
                          <div><dt className="text-muted">Budget</dt><dd className="font-semibold">{fmtXOF(cb.budget)}</dd></div>
                          <div><dt className="text-muted">Dépensé</dt><dd className="font-semibold">{fmtXOF(cb.spent)}</dd></div>
                          <div><dt className="text-muted">Restant</dt><dd className="font-semibold">{fmtXOF(cb.remaining)}</dd></div>
                        </dl>
                        <p className="mt-2 text-sm font-medium">{usageLabel(cb.spent, cb.budget)}</p>
                        {pct!==null && pct>100 && <p className="mt-1 text-sm font-semibold text-[#B91C1C]">Dépassement de {fmtXOF(cb.spent-cb.budget)} ({Math.round(pct-100)} points au-delà du budget).</p>}
                        <div className="mt-2 h-2 overflow-hidden rounded bg-line" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(barWidth(cb.spent, cb.budget))} aria-label={usageLabel(cb.spent, cb.budget)}>
                          <div className={pct===null ? 'h-2 bg-line' : pct>100 || pct>=80 ? 'h-2 bg-[#B91C1C]' : pct>=60 ? 'h-2 bg-[#D97706]' : 'h-2 bg-wine'} style={{width: `${barWidth(cb.spent, cb.budget)}%`}} />
                        </div>
                        <button type="button" onClick={()=>{ setSelectedCategory(cb.category); setSelectedProjectId(null); setTxSearch(''); setTab('transactions') }} className="mt-3 rounded-lg bg-wine px-3 py-2 text-sm font-medium text-white">Voir les dépenses associées</button>
                      </article>
                    )
                  })}
                </div>
              )}
            </>
          ) : tab==='documents' ? (
            <>
              <h1 className="text-2xl font-bold sm:text-3xl">Documents</h1>
              <p className="mt-1 text-sm text-muted">Pièces jointes hiérarchisées : projet → transaction → document.</p>
                                <section aria-labelledby="docs-title" className="rounded-2xl border border-line bg-card p-4 md:col-span-2">
                  <h2 id="docs-title" className="font-semibold">Documents</h2>
                  <p className="mt-1 text-sm text-muted">Hiérarchie : projet → transaction → document. Ouvrez un projet, puis une transaction, pour voir, télécharger, remplacer ou supprimer ses pièces — sans saisir d’identifiant.</p>
                  <input className="mt-3 w-full rounded border border-line bg-ivory px-3 py-2" placeholder="Rechercher un projet ou une transaction…" value={docSearch} onChange={e=>setDocSearch(e.target.value)} aria-label="Rechercher dans les documents" />
                  <div className="mt-3 grid gap-3">
                    {projects.filter(p=>!docSearch || p.name.toLowerCase().includes(docSearch.toLowerCase())).map(p=>(
                      <div key={p.id} className="rounded border border-line bg-ivory">
                        <button type="button" className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left font-medium" onClick={()=>{ const next = expandedProjectId===p.id ? null : p.id; setExpandedProjectId(next); if(next!==null){ setSelectedPid(p.id); loadProjectDocs(p.id) } }} aria-expanded={expandedProjectId===p.id}>
                          <span>{expandedProjectId===p.id ? '▾' : '▸'} {p.name}</span>
                          <span className="text-xs text-muted">Projet</span>
                        </button>
                        {expandedProjectId===p.id && (
                          <div className="border-t border-line px-3 py-3">
                            <div className="mb-2 flex flex-wrap items-center gap-2">
                              <span className="text-sm font-medium">Documents du projet</span>
                              <label className="rounded border border-line px-2 py-1 cursor-pointer text-sm">Uploader un document
                                <input type="file" className="hidden" onChange={e=>uploadToProject(p.id, e.target as HTMLInputElement)} />
                              </label>
                              <span className="text-sm text-muted">{projectDocs.length} document(s)</span>
                            </div>
                            <ul className="grid gap-2">{projectDocs.map(documentRow)}</ul>
                            <h3 className="mt-4 text-sm font-semibold">Transactions de ce projet</h3>
                            <ul className="mt-2 grid gap-2">
                              {transactions.filter(t=>t.project_id===p.id && (!docSearch || (t.description||'').toLowerCase().includes(docSearch.toLowerCase()))).map(t=>(
                                <li key={t.id} className="rounded border border-line bg-card">
                                  <button type="button" className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left" onClick={()=>{ const next = expandedTxId===t.id ? null : t.id; setExpandedTxId(next); if(next!==null){ setSelectedTid(t.id); loadTxDocs(t.id) } }} aria-expanded={expandedTxId===t.id}>
                                    <span>{expandedTxId===t.id ? '▾' : '▸'} {t.description} — {t.transaction_date} — {fmtXOF(t.amount_xof)}</span>
                                    <span className="text-xs text-muted">Transaction</span>
                                  </button>
                                  {expandedTxId===t.id && (
                                    <div className="border-t border-line px-3 py-3">
                                      <div className="mb-2 flex flex-wrap items-center gap-2">
                                        <span className="text-sm font-medium">Documents de la transaction</span>
                                        <label className="rounded border border-line px-2 py-1 cursor-pointer text-sm">Uploader un document
                                          <input type="file" className="hidden" onChange={e=>uploadToTransaction(t.id, e.target as HTMLInputElement)} />
                                        </label>
                                        <span className="text-sm text-muted">{(txDocs[t.id]||[]).length} document(s)</span>
                                      </div>
                                      <ul className="grid gap-2">{(txDocs[t.id]||[]).map(documentRow)}</ul>
                                    </div>
                                  )}
                                </li>
                              ))}
                            </ul>
                            {transactions.filter(t=>t.project_id===p.id && (!docSearch || (t.description||'').toLowerCase().includes(docSearch.toLowerCase()))).length===0 && <p className="mt-2 text-sm text-muted">Aucune transaction pour ce projet.</p>}
                          </div>
                        )}
                      </div>
                    ))}
                    {projects.length===0 && <p className="text-sm text-muted">Aucun projet pour le moment.</p>}
                  </div>
                </section>
            </>
          ) : tab==='settings' ? (
            <>
              <h1 className="text-2xl font-bold sm:text-3xl">Réglages</h1>
              <p className="mt-1 text-sm text-muted">Préférences d’affichage, exports et gestion des documents.</p>
              <div className="mt-5 grid gap-4 md:grid-cols-2">
                <section aria-labelledby="pref-title" className="rounded-2xl border border-line bg-card p-4">
                  <h2 id="pref-title" className="font-semibold">Affichage</h2>
                  <p className="mt-2 text-sm text-muted">Limite IP : {rateInfo.ipRemaining} · Limite token : {rateInfo.tokenRemaining}</p>
                  <fieldset className="mt-3">
                    <legend className="text-sm font-medium">Thème</legend>
                    <div className="mt-2 flex gap-2" role="group" aria-label="Choisir le thème">
                      <button type="button" aria-pressed={theme==='light'} onClick={()=>setTheme('light')} className={`rounded-lg px-4 py-2 font-medium ${theme==='light' ? 'bg-wine text-white' : 'border border-line bg-ivory'}`}>☀️ Clair</button>
                      <button type="button" aria-pressed={theme==='dark'} onClick={()=>setTheme('dark')} className={`rounded-lg px-4 py-2 font-medium ${theme==='dark' ? 'bg-wine text-white' : 'border border-line bg-ivory'}`}>🌙 Sombre</button>
                    </div>
                  </fieldset>
                  <label className="mt-4 flex items-center gap-2"><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/> Afficher les éléments archivés</label>
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <label htmlFor="global-threshold" className="text-sm font-medium">Seuil global de dépassement (%)</label>
                    <input id="global-threshold" type="number" min="0" max="100" step="1" defaultValue="10" className="w-24 rounded-lg border border-line bg-ivory px-3 py-2"/>
                    <button type="button" onClick={async()=>{ const el=document.getElementById('global-threshold') as HTMLInputElement; const v=Number(el.value); const r=await fetch(`${API_BASE}/settings/overrun-threshold`,{method:'PUT',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({threshold_pct:v})}); if(!r.ok) alert('Seuil refusé : administrateur requis ou valeur invalide (0 à 100)') }} className="rounded-lg bg-wine px-3 py-2 font-medium text-white">Enregistrer</button>
                    <span className="text-sm text-muted">Défaut 10 % ; un seuil de 0 % est explicite. Le seuil du projet reste prioritaire.</span>
                  </div>
                </section>
                <section aria-labelledby="pm-title" className="rounded-2xl border border-line bg-card p-4">
                  <h2 id="pm-title" className="font-semibold">Moyens de paiement</h2>
                  <p className="mt-1 text-sm text-muted">Wave, Orange Money, MTN Money, Autres et vos moyens personnalisés. Les numéros de compte et de carte sont masqués à l’affichage (4 derniers chiffres).</p>
                  <ul className="mt-3 grid gap-2 text-sm">
                    {paymentMethods.map(m=>(
                      <li key={m.id} className="flex flex-wrap items-center gap-2 rounded border border-line bg-ivory px-3 py-2">
                        <span className="font-medium">{m.name}</span>
                        {m.bank_name && <span className="text-muted">{m.bank_name}</span>}
                        {m.account_number && <span className="text-muted">Compte {m.account_number}</span>}
                        {m.card_number && <span className="text-muted">Carte {m.card_number}</span>}
                        <button type="button" className="rounded border border-line px-2 py-1" onClick={()=>setPmForm({id:m.id, name:m.name, bank_name:m.bank_name||'', account_number:'', card_number:''})}>Modifier</button>
                        <button type="button" className="rounded bg-[#B91C1C] px-2 py-1 text-white" onClick={async()=>{ if(!confirm(`Supprimer le moyen de paiement « ${m.name} » ?`)) return; const r=await fetch(`${API_BASE}/payment_methods/${m.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ loadPaymentMethods() } else alert('Suppression impossible : moyen de paiement utilisé ou introuvable') }}>Supprimer</button>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <input aria-label="Nom du moyen de paiement" placeholder="Nom (ex. Wave)" value={pmForm.name} onChange={e=>setPmForm({...pmForm, name:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Nom de la banque" placeholder="Banque" value={pmForm.bank_name} onChange={e=>setPmForm({...pmForm, bank_name:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Numéro de compte" placeholder="Numéro de compte" value={pmForm.account_number} onChange={e=>setPmForm({...pmForm, account_number:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Numéro de carte" placeholder="Numéro de carte" value={pmForm.card_number} onChange={e=>setPmForm({...pmForm, card_number:e.target.value})} className="border rounded p-2" />
                  </div>
                  <button type="button" className="mt-3 rounded-lg bg-wine px-3 py-2 font-medium text-white" onClick={async()=>{ const payload={name:pmForm.name.trim(), bank_name:pmForm.bank_name||null, account_number:pmForm.account_number||null, card_number:pmForm.card_number||null}; const r=await fetch(pmForm.id?`${API_BASE}/payment_methods/${pmForm.id}`:`${API_BASE}/payment_methods`,{method:pmForm.id?'PUT':'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify(payload)}); if(r.ok){ setPmForm({id:0, name:'', bank_name:'', account_number:'', card_number:''}); loadPaymentMethods() } else alert('Enregistrement impossible : nom requis ou déjà existant') }}>{pmForm.id ? 'Mettre à jour' : 'Ajouter'}</button>
                </section>
                <section aria-labelledby="payees-title" className="rounded-2xl border border-line bg-card p-4 md:col-span-2">
                  <h2 id="payees-title" className="font-semibold">Contreparties</h2>
                  <p className="mt-1 text-sm text-muted">Personnes, sociétés et organismes : identité, contact et coordonnées bancaires. Les numéros de compte, IBAN et Mobile Money sont masqués à l’affichage (4 derniers chiffres).</p>
                  <ul className="mt-3 grid gap-2 text-sm">
                    {payees.map(p=>(
                      <li key={p.id} className="flex flex-wrap items-center gap-2 rounded border border-line bg-ivory px-3 py-2">
                        <span className="font-medium">{p.name}</span>
                        <span className="rounded bg-wine-soft px-2 py-0.5 text-xs text-white">{p.type || 'personne'}</span>
                        {p.company && <span className="text-muted">{p.company}</span>}
                        {p.phone && <span className="text-muted">{p.phone}</span>}
                        {p.email && <span className="text-muted">{p.email}</span>}
                        {p.account_number && <span className="text-muted">Compte {p.account_number}</span>}
                        {p.iban && <span className="text-muted">IBAN {p.iban}</span>}
                        {p.mobile_money && <span className="text-muted">Mobile Money {p.mobile_money}</span>}
                        <button type="button" className="rounded border border-line px-2 py-1" onClick={()=>setPayeeForm({id:p.id, first_name:p.first_name||'', last_name:p.last_name||'', company:p.company||'', type:p.type||'personne', phone:p.phone||'', email:p.email||'', address:p.address||'', account_number:'', iban:'', swift:p.swift||'', mobile_money:''})}>Modifier</button>
                        <button type="button" className="rounded bg-[#B91C1C] px-2 py-1 text-white" onClick={async()=>{ if(!confirm(`Supprimer la contrepartie « ${p.name} » ?`)) return; const r=await fetch(`${API_BASE}/payees/${p.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ loadPayees() } else alert('Suppression impossible : contrepartie utilisée ou introuvable') }}>Supprimer</button>
                      </li>
                    ))}
                  </ul>
                  <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <input aria-label="Prénom de la contrepartie" placeholder="Prénom" value={payeeForm.first_name} onChange={e=>setPayeeForm({...payeeForm, first_name:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Nom de la contrepartie" placeholder="Nom" value={payeeForm.last_name} onChange={e=>setPayeeForm({...payeeForm, last_name:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Société" placeholder="Société" value={payeeForm.company} onChange={e=>setPayeeForm({...payeeForm, company:e.target.value})} className="border rounded p-2" />
                    <select aria-label="Type de contrepartie" value={payeeForm.type} onChange={e=>setPayeeForm({...payeeForm, type:e.target.value})}><option value="personne">Personne</option><option value="entreprise">Entreprise</option><option value="organisme">Organisme</option></select>
                    <input aria-label="Téléphone" placeholder="Téléphone / contact" value={payeeForm.phone} onChange={e=>setPayeeForm({...payeeForm, phone:e.target.value})} className="border rounded p-2" />
                    <input aria-label="E-mail" placeholder="E-mail" value={payeeForm.email} onChange={e=>setPayeeForm({...payeeForm, email:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Adresse" placeholder="Adresse" value={payeeForm.address} onChange={e=>setPayeeForm({...payeeForm, address:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Numéro de compte" placeholder="Numéro de compte" value={payeeForm.account_number} onChange={e=>setPayeeForm({...payeeForm, account_number:e.target.value})} className="border rounded p-2" />
                    <input aria-label="IBAN" placeholder="IBAN" value={payeeForm.iban} onChange={e=>setPayeeForm({...payeeForm, iban:e.target.value})} className="border rounded p-2" />
                    <input aria-label="SWIFT" placeholder="SWIFT / BIC" value={payeeForm.swift} onChange={e=>setPayeeForm({...payeeForm, swift:e.target.value})} className="border rounded p-2" />
                    <input aria-label="Mobile Money" placeholder="Mobile Money" value={payeeForm.mobile_money} onChange={e=>setPayeeForm({...payeeForm, mobile_money:e.target.value})} className="border rounded p-2" />
                  </div>
                  <button type="button" className="mt-3 rounded-lg bg-wine px-3 py-2 font-medium text-white" onClick={async()=>{ const r=await fetch(payeeForm.id?`${API_BASE}/payees/${payeeForm.id}`:`${API_BASE}/payees`,{method:payeeForm.id?'PUT':'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify(payeeForm)}); if(r.ok){ setPayeeForm({id:0, first_name:'', last_name:'', company:'', type:'personne', phone:'', email:'', address:'', account_number:'', iban:'', swift:'', mobile_money:''}); loadPayees() } else alert('Enregistrement impossible : prénom, nom ou société requis') }}>{payeeForm.id ? 'Mettre à jour' : 'Ajouter'}</button>
                </section>
                <section aria-labelledby="export-title" className="rounded-2xl border border-line bg-card p-4">
                  <h2 id="export-title" className="font-semibold">Exports</h2>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button type="button" onClick={exportTxCsv} className="rounded-lg bg-wine px-3 py-2 text-white">Exporter les transactions (CSV)</button>
                    <button type="button" onClick={exportAccounting} className="rounded-lg bg-line px-3 py-2">Export comptable</button>
                    <button type="button" onClick={exportAccountingXlsx} className="rounded-lg bg-line px-3 py-2">Export Excel</button>
                  </div>
                </section>
              </div>
            </>
          ) : (
            <>
                            <section className="mb-6 rounded-xl border border-line bg-card p-4" aria-label="Dépenses">
                <h2 className="mb-3 text-lg font-semibold">Dépenses</h2>
                <p className="mb-3 text-sm text-muted">Dépenses autonomes, sans projet : anciennement achats mensuels et factures. Chaque dépense porte un type (fixe, occasionnelle, courante) et une catégorie. Saisie manuelle validée avant enregistrement.</p>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  <select aria-label="Type de dépense" value={expenseForm.kind} onChange={e=>setExpenseForm({...expenseForm, kind:e.target.value})}><option value="fixe">Fixe</option><option value="occasionnelle">Occasionnelle</option><option value="courante">Courante</option></select>
                  <select aria-label="Catégorie de dépense" value={expenseForm.category} onChange={e=>{ const category=e.target.value; setExpenseForm({...expenseForm, category, subcategory:EXPENSE_CATEGORIES[category][0]}) }}>{Object.keys(EXPENSE_CATEGORIES).map(c=><option key={c} value={c}>{c}</option>)}</select>
                  <select aria-label="Sous-catégorie de dépense" value={expenseForm.subcategory} onChange={e=>setExpenseForm({...expenseForm, subcategory:e.target.value})}>{(EXPENSE_CATEGORIES[expenseForm.category] || []).map(s=><option key={s} value={s}>{s}</option>)}</select>
                  <input aria-label="Libellé de la dépense" placeholder="Libellé (ex. Courses, Loyer…)" value={expenseForm.label} onChange={e=>setExpenseForm({...expenseForm, label:e.target.value})} className="border rounded p-2" />
                  <input aria-label="Magasin" placeholder="Magasin (optionnel)" value={expenseForm.store} onChange={e=>setExpenseForm({...expenseForm, store:e.target.value})} className="border rounded p-2" />
                  <input aria-label="Date de la dépense" type="date" value={expenseForm.expense_date} onChange={e=>setExpenseForm({...expenseForm, expense_date:e.target.value})} className="border rounded p-2" />
                  <input aria-label="Quantité" placeholder="Quantité (optionnel)" type="number" value={expenseForm.quantity} onChange={e=>setExpenseForm({...expenseForm, quantity:e.target.value})} className="border rounded p-2" />
                  <input aria-label="Unité" placeholder="Unité (kg, L…)" value={expenseForm.unit} onChange={e=>setExpenseForm({...expenseForm, unit:e.target.value})} className="border rounded p-2" />
                  <input aria-label="Montant XOF" placeholder="Montant XOF" type="number" value={expenseForm.amount_xof} onChange={e=>setExpenseForm({...expenseForm, amount_xof:e.target.value})} className="border rounded p-2" />
                  <select aria-label="Moyen de paiement" value={expenseForm.payment_method_id} onChange={e=>setExpenseForm({...expenseForm, payment_method_id:e.target.value})}><option value="">— Moyen de paiement —</option>{paymentMethods.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select>
                  <select aria-label="Contrepartie" value={expenseForm.payee_id} onChange={e=>setExpenseForm({...expenseForm, payee_id:e.target.value})}><option value="">— Contrepartie —</option>{payees.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select>
                  <input aria-label="Période" placeholder="Période (ex. 2026-01)" value={expenseForm.period} onChange={e=>setExpenseForm({...expenseForm, period:e.target.value})} className="border rounded p-2" />
                </div>
                  {expenseFormError && <p role="alert" className="mt-2 text-sm font-medium text-[#B91C1C]">{expenseFormError}</p>}
                <button type="button" className="mt-3 rounded-lg bg-wine px-3 py-2 font-medium text-white" onClick={async()=>{ const formError = validateExpenseForm(expenseForm); if(formError){ setExpenseFormError(formError); return } setExpenseFormError(''); const r=await fetch(`${API_BASE}/expenses`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({...expenseForm, quantity:expenseForm.quantity?Number(expenseForm.quantity):null, amount_xof:Number(expenseForm.amount_xof), payment_method_id:expenseForm.payment_method_id?Number(expenseForm.payment_method_id):null, payee_id:expenseForm.payee_id?Number(expenseForm.payee_id):null})}); if(r.ok){ loadExpenses() } else alert('Dépense refusée : vérifier type, catégorie, sous-catégorie, libellé, date et montant') }}>Ajouter une dépense</button>
                <ul className="mt-3 text-sm">{expenses.map(e=><li key={e.id}>{e.expense_date} — {e.label} [{e.kind}] {e.category} / {e.subcategory} : {e.amount_xof} XOF{e.payment_method_id ? ` · ${paymentMethods.find(m=>m.id===e.payment_method_id)?.name || 'Moyen #' + e.payment_method_id}` : ''}{e.payee_id ? ` · ${payees.find(p=>p.id===e.payee_id)?.name || 'Contrepartie #' + e.payee_id}` : ''}</li>)}</ul>
              </section>
              <h1 className="text-2xl font-bold sm:text-3xl">Transactions</h1>
              <p className="mt-1 text-sm text-muted">Date, description, projet, montant d’origine et équivalent XOF.</p>
              {selectedCategory !== null && <div className="mt-4 rounded-2xl border border-wine/40 bg-saffron p-3 text-sm">Filtré par catégorie : <strong>{selectedCategory}</strong> ({categoryTx.length} dépense(s) associée(s)) <button type="button" onClick={()=>setSelectedCategory(null)} className="ml-2 rounded-lg bg-wine px-3 py-1 text-white">Effacer le filtre</button></div>}
              {detailTx && (
                <section aria-labelledby="detail-tx-title" className="mt-4 rounded-2xl border border-wine/30 bg-saffron/50 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <h2 id="detail-tx-title" className="text-xl font-bold">{detailTx.description}</h2>
                    <button type="button" onClick={()=>setDetailTxId(null)} aria-label="Fermer le détail de la transaction" className="rounded-lg border border-line bg-card px-3 py-2">✕ Fermer</button>
                  </div>
                  <dl className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-3 lg:grid-cols-4">
                    <div><dt className="text-muted">Date</dt><dd className="font-semibold">{detailTx.transaction_date}</dd></div>
                    <div><dt className="text-muted">Projet</dt><dd className="font-semibold">{detailTx.project}</dd></div>
                    <div><dt className="text-muted">Montant d’origine</dt><dd className="font-semibold">{detailTx.amount_original} {detailTx.currency_original}</dd></div>
                    <div><dt className="text-muted">Équivalent XOF</dt><dd className="font-semibold">{fmtXOF(detailTx.amount_xof)}</dd></div>
                    <div><dt className="text-muted">Type</dt><dd className="font-semibold">{detailTx.transaction_type || 'simple'}</dd></div>
                    <div><dt className="text-muted">Fréquence</dt><dd className="font-semibold">{detailTx.recurrence_frequency || '—'}</dd></div>
                    <div><dt className="text-muted">Paiement</dt><dd className="font-semibold">{detailTx.payment_method_name || '—'}</dd></div>
                    <div><dt className="text-muted">Contrepartie</dt><dd className="font-semibold">{detailTx.payee_name || '—'}</dd></div>
                    <div><dt className="text-muted">Source de financement</dt><dd className="font-semibold">{detailTx.funding_source || '—'}</dd></div>
                    <div><dt className="text-muted">Archivée</dt><dd className="font-semibold">{detailTx.is_archived ? 'Oui' : 'Non'}</dd></div>
                  </dl>
                  <p className="mt-3 text-sm"><strong>Tags :</strong> {Array.isArray(detailTx.tags) && detailTx.tags.length ? detailTx.tags.join(', ') : '—'}</p>
                  <p className="mt-1 text-sm text-muted">Documents associés : {detailTxId===selectedTid ? docs.length : 0} chargé(s). Utilisez « Doc » sur la ligne pour joindre une pièce.</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button type="button" onClick={()=>{ setEditingTxId(detailTx.id); setNewTx({project_id:detailTx.project_id||1, description:detailTx.description, amount_xof:String(detailTx.amount_xof), transaction_date:detailTx.transaction_date, currency:detailTx.currency_original||'XOF', tags:Array.isArray(detailTx.tags)?detailTx.tags.join(', '):'', transaction_type:detailTx.transaction_type||'simple', recurrence_frequency:detailTx.recurrence_frequency||'', payment_method_id:detailTx.payment_method_id||null, payee_id:detailTx.payee_id||null, funding_source:detailTx.funding_source||''}); setShowNewTx(true) }} className="rounded-lg bg-wine px-3 py-2 font-medium text-white">Modifier</button>
                  </div>
                </section>
              )}
              {selectedProjectId !== null && <div className="bg-saffron border border-wine/40 text-ink p-2 rounded mb-3 text-sm">Filtré par projet : <strong>{projects.find(p=>p.id===selectedProjectId)?.name}</strong> (ID {selectedProjectId}) <button onClick={()=>setSelectedProjectId(null)} className="ml-2 px-2 py-0.5 bg-wine text-white rounded">Effacer le filtre</button></div>}
              <div className="flex gap-2 mb-3 items-center flex-wrap">
                <input placeholder="Filtrer description / projet" value={txSearch} onChange={e=>setTxSearch(e.target.value)} className="border rounded p-2 flex-1 min-w-[200px]"/>
                <input type="date" value={txDateFrom} onChange={e=>setTxDateFrom(e.target.value)} className="border rounded p-2"/>
                <input type="date" value={txDateTo} onChange={e=>setTxDateTo(e.target.value)} className="border rounded p-2"/>
                <input placeholder="Montant min" type="number" value={txAmountMin} onChange={e=>setTxAmountMin(e.target.value)} className="border rounded p-2 w-32"/>
                <input placeholder="Montant max" type="number" value={txAmountMax} onChange={e=>setTxAmountMax(e.target.value)} className="border rounded p-2 w-32"/>
                <button onClick={()=>setShowNewTx(s=>!s)} className="text-sm bg-wine text-white px-3 py-1 rounded">{showNewTx?'Annuler':'Nouvelle transaction'}</button>
                <button onClick={exportTxCsv} className="text-sm bg-wine text-white px-3 py-1 rounded">Exporter CSV</button>
                <button onClick={exportAccounting} className="text-sm bg-wine-soft text-white px-3 py-1 rounded">Export comptable</button>
                <button onClick={exportAccountingXlsx} className="text-sm bg-wine-soft text-white px-3 py-1 rounded">Export Excel</button>
              </div>
              {showNewTx && (
                <div className={'rounded-2xl border border-line bg-card p-4 mb-4'}>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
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
                    <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={newTx.is_advance} onChange={e=>setNewTx({...newTx, is_advance:e.target.checked})} aria-label="C’est une avance"/> C’est une avance</label>
                    <select value={newTx.advance_id ?? ''} onChange={e=>setNewTx({...newTx, advance_id:e.target.value ? Number(e.target.value) : null})} className="border rounded p-2" disabled={!newTx.is_advance} aria-label="Avance liée">
                      <option value="">— Avance liée (détail) —</option>
                      {transactions.filter(x=>x.is_advance && x.project_id===newTx.project_id).map(x=><option key={x.id} value={x.id}>Avance #{x.id} · {x.amount_xof} XOF · {x.transaction_date}</option>)}
                    </select>
                    <input type="number" step="0.000001" placeholder="Taux bancaire réel (optionnel)" title="Si renseigné, ce taux remplace le taux figé/actualisé" value={newTx.exchange_rate} onChange={e=>setNewTx({...newTx, exchange_rate:e.target.value})} className="border rounded p-2"/>
                    <input placeholder="Commentaire (requis uniquement au-delà du budget)" value={newTx.comment||''} onChange={e=>setNewTx({...newTx, comment:e.target.value})} className="border rounded p-2 col-span-2" aria-label="Commentaire"/>
                    <input type="file" onChange={e=>setNewTxFile(e.target.files?.[0]||null)} className="border rounded p-2 col-span-2"/>
                  </div>
                  {txFormError && <p role="alert" className="mt-2 text-sm font-medium text-[#B91C1C]">{txFormError}</p>}
                  <button onClick={async()=>{
                    const formError = validateTxForm(newTx)
                    if(formError){ setTxFormError(formError); return }
                    setTxFormError('')
                    const payload = {...newTx, amount_xof:Number(newTx.amount_xof||0), funding_source:newTx.funding_source||null, exchange_rate:newTx.exchange_rate!==''?Number(newTx.exchange_rate):null, approval_id:approvalId, comment:newTx.comment||null, recurrence_frequency:newTx.transaction_type==='recurring'?newTx.recurrence_frequency||null:null, advance_id:newTx.is_advance?newTx.advance_id:null, payment_method_id:newTx.payment_method_id?Number(newTx.payment_method_id):null, payee_id:newTx.payee_id?Number(newTx.payee_id):null, tags: newTx.tags ? newTx.tags.split(',').map(t=>t.trim()).filter(Boolean) : []}
                    const url = editingTxId ? `${API_BASE}/transactions/${editingTxId}` : `${API_BASE}/transactions`
                    const method = editingTxId ? 'PUT' : 'POST'
                    const r = await fetch(url,{method,headers:{'Content-Type':'application/json', Authorization:`Bearer ${token}`}, body:JSON.stringify(payload)})
                    if(r.ok){
                      const created = await r.json()
                      const txId = created.id || editingTxId
                      if(newTxFile && !editingTxId){
                        const form = new FormData()
                        form.append('file', newTxFile)
                        await fetch(`${API_BASE}/transactions/${txId}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
                      }
                      setShowNewTx(false); setEditingTxId(null)
                      setNewTx({project_id:1, description:'', amount_xof:'', transaction_date:'', currency:'XOF', tags:'', transaction_type:'simple', recurrence_frequency:'', payment_method_id:null, payee_id:null, funding_source:'', is_advance:false, advance_id:null, exchange_rate:'', comment:''})
                      setNewTxFile(null)
                      fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions)
                    } else if(r.status===403){ setApprovalStatus('approval_required: validation manuelle requise (commentaire requis). Demandez une validation ci-dessous.'); setApprovalId(null) } else alert(editingTxId ? 'Erreur modification' : 'Erreur création')
                  }} className="mt-2 bg-wine text-white px-4 py-2 rounded">{editingTxId ? 'Modifier transaction' : 'Créer transaction'}</button>
                  {approvalStatus && <div className="mt-4 rounded-xl border border-claydeep bg-clay p-3 text-sm" role="alert"><p>{approvalStatus}</p>{approvalId ? <p className="mt-1">Demande #{approvalId} — un approbateur authentifié (admin / responsable) doit décider. Statut actuel : <strong>pending</strong></p> : <button type="button" onClick={async()=>{ const r=await fetch(`${API_BASE}/approvals`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({project_id:newTx.project_id, amount_xof:Number(newTx.amount_xof||0), comment:newTx.comment||null, operation:{op:editingTxId?'update':'create', tid:editingTxId, project_id:newTx.project_id, description:newTx.description, amount_original:Number(newTx.amount_xof||0), currency_original:newTx.currency, transaction_date:newTx.transaction_date, is_advance:!!newTx.is_advance, advance_id:newTx.advance_id||null, transaction_type:newTx.transaction_type, recurrence_frequency:newTx.recurrence_frequency||null, payment_method_id:newTx.payment_method_id||null, payee_id:newTx.payee_id||null, funding_source:newTx.funding_source||null, exchange_rate:newTx.exchange_rate!==''?Number(newTx.exchange_rate):null}})}); if(r.ok){ const d=await r.json(); setApprovalId(d.id) } else alert('Demande de validation refusée') }} className="mt-2 rounded-lg bg-wine px-3 py-2 font-medium text-white">Demander une validation</button>}{approvalId && <div className="mt-3 flex gap-2"><button type="button" onClick={async()=>{ const r=await fetch(`${API_BASE}/approvals/${approvalId}/decide`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({decision:'approve'})}); if(r.ok){ setApprovalStatus('Décision approuvée par l’utilisateur authentifié. Re-soumettez le formulaire.'); } else alert('Décision refusée (approbateur non éligible ou déjà décidé)') }} className="rounded-lg bg-wine px-3 py-2 font-medium text-white">Approuver</button><button type="button" onClick={async()=>{ const r=await fetch(`${API_BASE}/approvals/${approvalId}/decide`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({decision:'reject'})}); if(r.ok){ setApprovalStatus('Décision de rejet enregistrée.'); setApprovalId(null) } else alert('Décision refusée') }} className="rounded-lg border border-line px-3 py-2">Rejeter</button></div>}</div>}
                </div>
              )}
              <div className="flex gap-2 items-center mb-3">
                <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/> Afficher archivés</label>
                {selectedTxIds.length>0 && <>
                  <button onClick={async()=>{ const r=await fetch(`${API_BASE}/transactions/bulk-archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedTxIds, archived:true})}); if(r.ok){ setSelectedTxIds([]); fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded">Archiver sélection ({selectedTxIds.length})</button>
                  <button onClick={async()=>{ if(!confirm('Supprimer la sélection ?')) return; const r=await fetch(`${API_BASE}/transactions/bulk-delete`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({ids:selectedTxIds})}); if(r.ok){ setSelectedTxIds([]); fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="text-xs bg-[#B91C1C] text-white px-2 py-1 rounded">Supprimer sélection</button>
                </>}
              </div>
              <ul className="mb-4 grid gap-3 md:hidden" aria-label="Transactions (vue mobile)">
                {pagedTx.length===0 && <li className="rounded-2xl border border-line bg-card p-4 text-muted">Aucune transaction ne correspond aux filtres actuels.</li>}
                {pagedTx.map(t=>(
                  <li key={t.id} className="rounded-2xl border border-line bg-card p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0"><p className="font-semibold">{t.description}</p><p className="text-sm text-muted">{t.transaction_date} · {t.project}</p></div>
                      <p className="text-right font-semibold">{t.amount_original} {t.currency_original}<span className="block text-sm font-normal text-muted">{fmtXOF(t.amount_xof)}</span></p>
                    </div>
                    <p className="mt-2 text-sm text-muted">{t.transaction_type}{t.recurrence_frequency ? ` · ${t.recurrence_frequency}` : ''} · {t.payment_method_name || 'Paiement —'} · {t.payee_name || 'Contrepartie —'}{t.funding_source ? ` · Source : ${t.funding_source}` : ''}{t.is_archived ? ' · Archivée' : ''}</p>
                    {Array.isArray(t.tags) && t.tags.length>0 && <p className="mt-1 text-sm text-muted">Tags : {t.tags.join(', ')}</p>}
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button type="button" onClick={()=>{ setDetailTxId(t.id); setSelectedTid(t.id) }} className="rounded-lg bg-wine px-3 py-2 text-sm font-medium text-white">Détail</button>
                      <button type="button" onClick={()=>{ setEditingTxId(t.id); setNewTx({project_id:t.project_id||1, description:t.description, amount_xof:String(t.amount_xof), transaction_date:t.transaction_date, currency:t.currency_original||'XOF', tags:Array.isArray(t.tags)?t.tags.join(', '):'', transaction_type:t.transaction_type||'simple', recurrence_frequency:t.recurrence_frequency||'', payment_method_id:t.payment_method_id||null, payee_id:t.payee_id||null, funding_source:t.funding_source||'', is_advance:!!t.is_advance, advance_id:t.advance_id||null, exchange_rate:t.exchange_rate_used?String(t.exchange_rate_used):''}); setShowNewTx(true) }} className="rounded-lg border border-line px-3 py-2 text-sm">Modifier</button>
                      <button type="button" onClick={async()=>{ const r=await fetch(`${API_BASE}/transactions/${t.id}/archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({archived:!t.is_archived})}); if(r.ok){ fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="rounded-lg border border-line px-3 py-2 text-sm">{t.is_archived ? 'Désarchiver' : 'Archiver'}</button>
                      <button type="button" onClick={async()=>{ if(!confirm(`Supprimer la transaction #${t.id} ?`)) return; const r=await fetch(`${API_BASE}/transactions/${t.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="rounded-lg bg-[#B91C1C] px-3 py-2 text-sm font-medium text-white">Supprimer</button>
                      <label className="flex min-h-11 items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm">Pièce <input type="file" className="max-w-36 text-xs" onChange={e=>setTxFiles(prev=>({...prev, [t.id]: e.target.files?.[0]||null}))} aria-label={`Pièce jointe transaction ${t.id}`}/></label>
                      <button type="button" onClick={async()=>{ const f=txFiles[t.id]; if(!f) return; const form=new FormData(); form.append('file', f); const r=await fetch(`${API_BASE}/transactions/${t.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}); if(r.ok){ alert('Document uploadé'); setTxFiles(prev=>({...prev, [t.id]: null})) } else alert('Erreur upload') }} className="rounded-lg border border-line px-3 py-2 text-sm">Uploader</button>
                    </div>
                  </li>
                ))}
              </ul>
              <div className='hidden overflow-x-auto rounded-2xl border border-line bg-card md:block'>
                <table className="w-full text-sm">
                  <thead className='bg-card2'>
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
                    {pagedTx.length===0 && <tr><td colSpan={14} className="p-6 text-center text-muted">Aucune transaction ne correspond aux filtres actuels.</td></tr>}
                    {pagedTx.map(t=>{
                      const txFile = txFiles[t.id] || null
                      return (
                      <tr key={t.id} className='border-t border-line'>
                        <td className="p-2">{t.id}</td>
                        <td className="p-2">{t.description}</td>
                        <td className="p-2">{t.amount_original?.toLocaleString()} <span className="inline-block bg-wine-soft text-white text-[10px] px-1.5 py-0.5 rounded">{t.currency_original}</span></td>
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
                          <button onClick={async()=>{ if(!txFile) return; const form=new FormData(); form.append('file', txFile); const r=await fetch(`${API_BASE}/transactions/${t.id}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form}); if(r.ok){ alert('Document uploadé'); setTxFiles(prev=>({...prev, [t.id]: null})) } else alert('Erreur upload') }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded mt-1">Doc</button>
                        </td>
                        <td className="p-2">
                          <button type="button" onClick={()=>{ setDetailTxId(t.id); setSelectedTid(t.id) }} className="text-xs bg-wine text-white px-2 py-1 rounded">Détail</button>{' '}
                          <button onClick={()=>{ setEditingTxId(t.id); setNewTx({project_id:t.project_id||1, description:t.description, amount_xof:String(t.amount_xof), transaction_date:t.transaction_date, currency:t.currency_original||'XOF', tags:Array.isArray(t.tags)?t.tags.join(', '):'', transaction_type:t.transaction_type||'simple', recurrence_frequency:t.recurrence_frequency||'', payment_method_id:t.payment_method_id||null, payee_id:t.payee_id||null, funding_source:t.funding_source||'', is_advance:!!t.is_advance, advance_id:t.advance_id||null, exchange_rate:t.exchange_rate_used?String(t.exchange_rate_used):''}); setShowNewTx(true) }} className="text-xs bg-wine-soft text-white px-2 py-1 rounded">Modifier</button>{' '}
                          <button onClick={async()=>{ if(!confirm(`Supprimer la transaction #${t.id} ?`)) return; const r=await fetch(`${API_BASE}/transactions/${t.id}`,{method:'DELETE',headers:{Authorization:`Bearer ${token}`}}); if(r.ok){ fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } else alert('Erreur suppression') }} className="text-xs bg-[#B91C1C] text-white px-2 py-1 rounded">Supprimer</button>{' '}
                          <button onClick={async()=>{ const r=await fetch(`${API_BASE}/transactions/${t.id}/archive`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({archived:!t.is_archived})}); if(r.ok){ fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } }} className="text-xs bg-[#92400E] text-white px-2 py-1 rounded">{t.is_archived ? 'Désarchiver' : 'Archiver'}</button>{' '}
                          {!t.project_id && <button onClick={async()=>{ const targetId=Number(window.prompt('ID du projet cible :', '')); if(!targetId) return; const comment=window.prompt('Commentaire (requis uniquement au-delà du budget) :', '')||''; const doReattach=async(approvalId:any)=>fetch(`${API_BASE}/transactions/${t.id}/reattach`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({project_id:targetId, comment:comment||null, approval_id:approvalId||null})}); let r=await doReattach(null); if(r.status===403 && window.confirm('Décision approuvée requise. Demander une validation ? La décision reste en attente jusqu\'à approbation explicite.')){ const d=await fetch(`${API_BASE}/approvals`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({project_id:targetId, amount_xof:Number(t.amount_xof||0), comment:comment||null, operation:{op:'reattach', tid:t.id}})}); if(d.ok){ const nd=await d.json(); if(!window.confirm(`Demande #${nd.id} créée (pending). Détails canoniques : transaction #${t.id}, projet cible ${targetId}, montant ${t.amount_xof} XOF. Approuver cette demande ?`)){ alert('Demande laissée en attente : aucune reprise sans approbation explicite.') } else { const dec=await fetch(`${API_BASE}/approvals/${nd.id}/decide`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({decision:'approve'})}); if(dec.ok){ r=await doReattach(nd.id); } else alert('Décision refusée (approbateur non éligible)') } } else alert('Demande de validation refusée') } if(r.ok){ fetch(`${API_BASE}/transactions`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>r.json()).then(setTransactions) } else if(r.status===422){ alert('Commentaire requis au-delà du budget') } else if(r.status===403){ alert('Décision approuvée requise ou non applicable à cette opération') } else alert('Erreur rattachement') }}className="text-xs bg-[#1D4ED8] text-white px-2 py-1 rounded">Rattacher</button>}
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
      <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-ivory/95 px-2 py-2 backdrop-blur lg:hidden" aria-label="Navigation mobile">
        <div className="mx-auto grid max-w-md grid-cols-5 gap-1">
          {NAV_ITEMS.map(([label, key, icon]) => (
            <button key={key} type="button" aria-current={tab===key ? 'page' : undefined} onClick={()=>setTab(key)} className={`flex min-h-11 flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-[11px] font-medium ${tab===key ? 'bg-wine text-white' : 'text-muted'}`}>
              <span aria-hidden="true">{icon}</span>{label}
            </button>
          ))}
        </div>
      </nav>
    </div>
  )
}

export default App
