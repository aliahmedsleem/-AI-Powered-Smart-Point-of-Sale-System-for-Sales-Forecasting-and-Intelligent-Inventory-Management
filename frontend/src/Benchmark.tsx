import {useEffect,useState} from 'react'
import {api,ForecastMetrics} from './api'
export default function Benchmark(){
 const [data,setData]=useState<Awaited<ReturnType<typeof api.benchmark>>|null>(null)
 const [error,setError]=useState(''),[mode,setMode]=useState<'validation'|'test_all'>('test_all')
 useEffect(()=>{api.benchmark().then(setData).catch(e=>setError(e.message))},[])
 const scores=data?.metrics[mode]
 const fmt=(v:number|null|undefined)=>v==null?'—':v.toFixed(4)
 return <section className="surface panel" style={{marginTop:18}}><div className="panel-head"><div><div className="eyebrow">RESEARCH BENCHMARK · M5</div><h2>AI model performance</h2><p>Academic evaluation only — not live store demand or purchase advice.</p></div><select aria-label="Evaluation split" value={mode} onChange={e=>setMode(e.target.value as typeof mode)}><option value="test_all">Independent test</option><option value="validation">Validation</option></select></div>{!data?<p className="muted">{error||'Loading benchmark…'}</p>:<><div className="forecast-summary"><div><span>Selected by validation MAE</span><strong>{data.metrics.selected.toUpperCase()}</strong></div><div><span>Sales series</span><strong>{data.metrics.series.toLocaleString()}</strong></div><div><span>Horizon</span><strong>{data.metrics.horizon} days</strong></div></div><div className="table-container"><table><thead><tr><th>Model</th><th>MAE</th><th>RMSE</th><th>WAPE</th><th>Bias</th></tr></thead><tbody>{Object.entries(scores??{}).map(([name,m]:[string,ForecastMetrics])=><tr key={name}><td>{name}{name===data.metrics.selected?' · Selected':''}</td><td>{fmt(m.MAE)}</td><td>{fmt(m.RMSE)}</td><td>{m.WAPE==null?'—':(m.WAPE*100).toFixed(2)+'%'}</td><td>{fmt(m.bias)}</td></tr>)}</tbody></table></div><p className="muted">Lower errors are better. Benchmark results do not establish operational inventory service levels.</p></>}</section>
}
