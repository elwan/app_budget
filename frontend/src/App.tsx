import React, { useEffect, useState } from 'react'

type Project = {id:number; name:string; category:string|null; budget_initial_xof:number; advance_xof:number; remaining_xof:number; status:string|null}

function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [summary, setSummary] = useState({total_budget:0,total_spent:0,deficit:0})
  const [token, setToken] = useState('')
  const [file, setFile] = useState<File|null>(null)

  useEffect(()=>{
    fetch('http://localhost:8000/auth/login', {method:'POST'}).then(r=>r.json()).then(d=>setToken(d.access_token))
  },[])

  useEffect(()=>{
    if(!token) return
    const headers = {Authorization:`Bearer ${token}`}
    fetch('http://localhost:8000/projects',{headers}).then(r=>r.json()).then(setProjects)
    fetch('http://localhost:8000/reports/summary',{headers}).then(r=>r.json()).then(setSummary)
  },[token])

  const [selectedTid, setSelectedTid] = useState<number>(1)
  const [docs, setDocs] = useState<any[]>([])
  const loadDocs = async (tid:number) => {
    const r = await fetch(`http://localhost:8000/transactions/${tid}/documents`,{headers:{Authorization:`Bearer ${token}`}})
    if(r.ok) setDocs(await r.json())
  }
  useEffect(()=>{ if(token) loadDocs(selectedTid) },[token,selectedTid])
  const upload = async () => {
    if(!file) return
    const form = new FormData()
    form.append('file', file)
    const r = await fetch(`http://localhost:8000/transactions/${selectedTid}/document`,{method:'POST',headers:{Authorization:`Bearer ${token}`},body:form})
    if(r.ok){ alert('Uploadé'); loadDocs(selectedTid) } else { alert('Erreur upload') }
  }

  return (
    <div style={{fontFamily:'sans-serif', padding:24}}>
      <h1>Budget App</h1>
      <h2>Dashboard</h2>
      <p>Total budget: {summary.total_budget.toLocaleString()} XOF</p>
      <p>Total spent: {summary.total_spent.toLocaleString()} XOF</p>
      <p>Déficit: {summary.deficit.toLocaleString()} XOF</p>
      <h3>Projets</h3>
      <ul>
        {projects.map(p=> <li key={p.id}>{p.name} - Restant: {p.remaining_xof.toLocaleString()} XOF</li>)}
      </ul>
      <h3>Upload facture</h3>
      <label>Transaction ID: <input type="number" value={selectedTid} onChange={e=>setSelectedTid(Number(e.target.value))} /></label><br/>
      <input type="file" onChange={e=>setFile(e.target.files?.[0]||null)} />
      <button onClick={upload}>Uploader</button>
      <h4>Documents</h4>
      <ul>
        {docs.map(d=> <li key={d.id}><a href={d.url} target="_blank">Document {d.id}</a> ({d.mime_type})</li>)}
      </ul>
    </div>
  )
}

export default App
