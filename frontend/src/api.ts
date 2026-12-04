export type Product = {id:number;sku:string;name:string;category:string;price:number;cost:number;stock:number;reorder_level:number}
export type Sale = {id:number;created_at:string;total:number;payment_method:string;items:{product_id:number;product_name:string;quantity:number;unit_price:number;line_total:number}[]}
export type Dashboard = {revenue:number;orders:number;products:number;low_stock_count:number;low_stock:{id:number;name:string;sku:string;stock:number;reorder_level:number}[];sales_chart:{date:string;revenue:number;orders:number}[];is_demo:boolean}

export type Session = {token:string;username:string;role:string}
export const getSession=():Session|null=>{try{return JSON.parse(sessionStorage.getItem('pos-session')||'null')}catch{return null}}
const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function request<T>(path:string,init?:RequestInit):Promise<T>{
  const res=await fetch(BASE+path,{...init,headers:{'Content-Type':'application/json',...(getSession()?{Authorization:'Bearer '+getSession()!.token}:{}),...init?.headers}})
  if(!res.ok){let detail='Request failed';try{const payload=await res.json();detail=typeof payload.detail==='string'?payload.detail:detail}catch{}throw new Error(detail)}
  return res.json() as Promise<T>
}

export type ForecastMetrics={MAE:number;WAPE:number|null;RMSE?:number;bias?:number}
export type ForecastProduct={id:number;name:string;stock:number;incoming:number;lead_days:number|null;reorder_point:number|null;suggested_order:number|null;expected_demand?:number|null;safety_stock?:number|null;risk_method?:'empirical'|'configured_buffer'|'unavailable';calibration_windows?:number;forecast:{date:string;units:number}[]}
export type ForecastResults={metrics:{selected:string;test:ForecastMetrics;validation?:Record<string,ForecastMetrics>;test_all?:Record<string,ForecastMetrics>};products:ForecastProduct[]}
export type InventoryPolicy={windows:number;coverage:number;mean_shortage:number;mean_excess:number;mean_target:number}
export const api={
 updateProduct:(id:number,product:Omit<Product,'id'|'stock'>)=>request<Product>('/api/products/'+id,{method:'PUT',body:JSON.stringify(product)}),
 inventoryBenchmark:()=>request<{scope:'academic';metrics:{model:string;lead_days:number;holdout_days:number;fixed_buffer:number;target_coverage:number;policies:Record<string,InventoryPolicy>}}>('/api/forecasts/benchmark/inventory'),
 benchmark:()=>request<{scope:'academic';dataset:string;metrics:{selected:string;series:number;horizon:number;validation:Record<string,ForecastMetrics>;test_all:Record<string,ForecastMetrics>}}>('/api/forecasts/benchmark'),
 forecastResults:()=>request<ForecastResults>('/api/forecasts/results'),
 exportHistory:async()=>{const r=await fetch(BASE+'/api/forecasts/export',{headers:{Authorization:'Bearer '+getSession()?.token}});if(!r.ok)throw new Error('Export failed');const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download='pos_sales.csv';a.click();URL.revokeObjectURL(url)},
 returns:(id:number)=>request<{id:number;product_id:number;quantity:number;amount:number;reason:string}[]>('/api/sales/'+id+'/returns'),
 returnItem:(id:number,data:{product_id:number;quantity:number;reason:string})=>request<unknown>('/api/sales/'+id+'/returns',{method:'POST',body:JSON.stringify(data)}),
 users:()=>request<{id:number;username:string;role:string}[]>('/api/auth/users'),
 resetPassword:(id:number,password:string)=>request<unknown>('/api/auth/users/'+id+'/password',{method:'POST',body:JSON.stringify({password})}),
 login:(username:string,password:string)=>request<Session>('/api/auth/login',{method:'POST',body:JSON.stringify({username,password})}),
 me:()=>request<{username:string;role:string}>('/api/auth/me'),
 addUser:(data:{username:string;password:string;role:string})=>request<unknown>('/api/auth/users',{method:'POST',body:JSON.stringify(data)}),
 suppliers:()=>request<{id:number;name:string;phone:string;lead_days:number}[]>('/api/purchasing/suppliers'),
 addSupplier:(data:{name:string;phone:string;lead_days:number})=>request<unknown>('/api/purchasing/suppliers',{method:'POST',body:JSON.stringify(data)}),
 purchaseOrders:()=>request<{id:number;supplier_id:number;product_id:number;quantity:number;unit_cost:number;status:string;created_at:string}[]>('/api/purchasing/orders'),
 addPurchase:(data:{supplier_id:number;product_id:number;quantity:number;unit_cost:number})=>request<unknown>('/api/purchasing/orders',{method:'POST',body:JSON.stringify(data)}),
 receivePurchase:(id:number)=>request<unknown>('/api/purchasing/orders/'+id+'/receive',{method:'POST'}),
  movements:()=>request<{id:number;product_id:number;quantity:number;reason:string;created_at:string}[]>('/api/inventory/movements'),
  adjustStock:(id:number,quantity:number,reason:string)=>request<unknown>('/api/inventory/'+id+'/adjust',{method:'POST',body:JSON.stringify({quantity,reason})}),
  dashboard:()=>request<Dashboard>('/api/dashboard'),
  products:()=>request<Product[]>('/api/products'),
  sales:()=>request<Sale[]>('/api/sales'),
  checkout:(items:{product_id:number;quantity:number}[],payment_method:'cash'|'card')=>request<Sale>('/api/checkout',{method:'POST',body:JSON.stringify({items,payment_method})}),
  createProduct:(product:Omit<Product,'id'>)=>request<Product>('/api/products',{method:'POST',body:JSON.stringify(product)}),
  forecastStatus:()=>request<{available:boolean;message:string}>('/api/forecasts/status')
}
