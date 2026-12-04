import {useEffect,useState} from 'react'
import type {Product} from './api'
import {api} from './api'
export default function StockMovements({products,onUpdated}:{products:Product[];onUpdated:()=>void}){
 const [id,setId]=useState('')
 const [qty,setQty]=useState('')
 const [reason,setReason]=useState('')
 const [message,setMessage]=useState('')
 const [busy,setBusy]=useState(false)
 const [rows,setRows]=useState<Awaited<ReturnType<typeof api.movements>>>([])
 const refresh=async()=>{try{setRows(await api.movements())}catch{setMessage('Unable to load stock history.')}}
 useEffect(()=>{void refresh()},[])
 return <section className="surface panel" style={{marginTop:18}}><div className="panel-head"><div><h2>Stock movements</h2><p>Record deliveries and corrections with an audit trail.</p></div></div><form className="form" onSubmit={async e=>{e.preventDefault();if(busy)return;setBusy(true);try{await api.adjustStock(Number(id),Number(qty),reason);setMessage('Stock updated successfully.');setQty('');setReason('');await refresh();onUpdated()}catch(e){setMessage(e instanceof Error?e.message:'Adjustment failed')}finally{setBusy(false)}}}><div className="form-grid"><label>Product<select required value={id} onChange={e=>setId(e.target.value)}><option value="">Select product</option>{products.map(p=><option key={p.id} value={p.id}>{p.name} ({p.stock})</option>)}</select></label><label>Quantity change<input type="number" required step="1" value={qty} onChange={e=>setQty(e.target.value)} placeholder="+10 or -5"/></label></div><label>Reason<input required minLength={3} maxLength={200} value={reason} onChange={e=>setReason(e.target.value)} placeholder="Supplier delivery or stock correction"/></label><button className="btn btn-primary" disabled={busy||!id||!Number(qty)}>{busy?'Saving…':'Record adjustment'}</button></form><p role="status" className="muted" style={{marginTop:12}}>{message}</p><div className="table-container"><table><thead><tr><th>Product</th><th>Change</th><th>Reason</th><th>Date</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{products.find(p=>p.id===r.product_id)?.name??r.product_id}</td><td>{r.quantity>0?'+':''}{r.quantity}</td><td>{r.reason}</td><td>{new Date(r.created_at).toLocaleString()}</td></tr>)}</tbody></table>{!rows.length&&<div className="empty">No movements recorded yet.</div>}</div></section>
}
