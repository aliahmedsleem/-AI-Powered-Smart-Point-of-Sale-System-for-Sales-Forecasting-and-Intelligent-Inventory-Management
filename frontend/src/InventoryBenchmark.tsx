import {useEffect,useState} from 'react'
import {BarChart,Bar,XAxis,YAxis,Tooltip,ResponsiveContainer,CartesianGrid} from 'recharts'
import {api} from './api'
const labels:Record<string,string>={none:'No buffer',fixed:'Fixed buffer',empirical:'Calibrated buffer'}
export default function InventoryBenchmark(){
 const [data,setData]=useState<Awaited<ReturnType<typeof api.inventoryBenchmark>>|null>(null)
 const [error,setError]=useState('')
 useEffect(()=>{api.inventoryBenchmark().then(setData).catch(e=>setError(e.message))},[])
 const m=data?.metrics
 const rows=m?['none','fixed','empirical'].map(k=>({name:labels[k],...m.policies[k],percent:m.policies[k].coverage*100})):[]
 return <section className="surface panel" style={{marginTop:18}}><div className="eyebrow">RESEARCH BENCHMARK · INVENTORY</div><h2>Inventory policy evaluation</h2><p className="muted">Historical lead-time demand coverage, not a live inventory simulation.</p>{!m?<p role="status">{error||'Loading evaluation…'}</p>:<><div className="forecast-summary"><div><span>Lead time</span><strong>{m.lead_days} days</strong></div><div><span>Fixed buffer</span><strong>{m.fixed_buffer} units</strong></div><div><span>Target coverage</span><strong>{(m.target_coverage*100).toFixed(0)}%</strong></div></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={rows}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="name"/><YAxis domain={[0,100]} unit="%"/><Tooltip formatter={(v)=>Number(v).toFixed(2)+'%'}/><Bar dataKey="percent" name="Demand coverage" fill="#2563eb" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div><div className="table-container"><table><thead><tr><th>Policy</th><th>Windows</th><th>Coverage</th><th>Mean shortage</th><th>Mean excess</th><th>Mean target</th></tr></thead><tbody>{rows.map(r=><tr key={r.name}><td>{r.name}</td><td>{r.windows.toLocaleString()}</td><td>{r.percent.toFixed(2)}%</td><td>{r.mean_shortage.toFixed(2)}</td><td>{r.mean_excess.toFixed(2)}</td><td>{r.mean_target.toFixed(2)}</td></tr>)}</tbody></table></div><p className="muted">Compare coverage alongside excess inventory. Target coverage is not a guaranteed service level.</p></>}</section>
}
