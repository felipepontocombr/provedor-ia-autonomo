'use client';
import {useState,useEffect} from 'react';
type Child={id:string;label:string;suspended:boolean;allowance_microbrl:number;token_allowance:number};
type Report={accounts:{subaccount_id:string;completed_requests:number;projected_margin_microbrl:number}[]};
type API=(path:string,method?:string,body?:unknown)=>Promise<any>;
const money=(n:number)=>new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(n/1000000);
export default function ResellerPanel({api}:{api:API}) {
 const [children,setChildren]=useState<Child[]>([]),[report,setReport]=useState<Report>({accounts:[]});
 const [label,setLabel]=useState(''),[allowance,setAllowance]=useState('0.10'),[tokens,setTokens]=useState('100000');
 const [secret,setSecret]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
 async function load(){const [c,r]=await Promise.all([api('reseller/subaccounts'),api('reseller/report')]);setChildren(c);setReport(r);}
 useEffect(()=>{load().catch(e=>setNotice(String(e)));},[]);
 async function run(task:()=>Promise<void>){setBusy(true);try{await task();await load();}catch(e){setNotice(e instanceof Error?e.message:'Operação indisponível');}finally{setBusy(false);}}
 const projected=report.accounts.reduce((sum,row)=>sum+row.projected_margin_microbrl,0);
 return <article className="card"><div className="section-title"><h3>Central do revendedor</h3><button disabled={busy} className="secondary" onClick={()=>run(load)}>Atualizar</button></div>
 <p className="small">Subcontas de API usam sua carteira compartilhada. O limite autorizado de cada subconta é uma cota de uso; não representa pagamento recebido.</p>
 <p>Margem projetada: <b>{money(projected)}</b></p><p className="small">Projeção sobre solicitações concluídas; custos reais do fornecedor e recebimentos ainda não verificados.</p>
 <form onSubmit={e=>{e.preventDefault();run(async()=>{const r=await api('reseller/subaccounts','POST',{label,allowance_microbrl:Math.round(Number(allowance)*1000000),token_allowance:Number(tokens)});setSecret(r.key);setLabel('');setNotice('Subconta criada. Copie a chave agora.');});}}>
 <label>Nome da subconta<input required maxLength={80} value={label} onChange={e=>setLabel(e.target.value)}/></label>
 <div className="columns"><label>Cota de uso (R$)<input required type="number" min="0" max="1000000" step="0.01" value={allowance} onChange={e=>setAllowance(e.target.value)}/></label><label>Cota de tokens<input required type="number" min="0" max="1000000000000" step="1" value={tokens} onChange={e=>setTokens(e.target.value)}/></label></div>
 <button disabled={busy}>Criar subconta de API</button></form>
 <p role="status" className="small">{notice}</p>
 {secret&&<div className="secret"><code>{secret}</code><br/><button className="secondary" onClick={()=>setSecret('')}>Ocultar chave</button></div>}
 <div className="table-wrap"><table><thead><tr><th>Subconta</th><th>Cota disponível</th><th>Tokens</th><th>Estado e ações</th></tr></thead><tbody>{children.map(c=><tr key={c.id}><td>{c.label}</td><td>{money(c.allowance_microbrl)}</td><td>{c.token_allowance.toLocaleString('pt-BR')}</td><td><button className="secondary" disabled={busy} onClick={()=>run(async()=>{await api('reseller/subaccounts/'+c.id,'PATCH',{suspended:!c.suspended});setNotice(c.suspended?'Subconta reativada.':'Subconta suspensa.');})}>{c.suspended?'Reativar':'Suspender'}</button> <button className="secondary" disabled={busy} onClick={()=>run(async()=>{const r=await api('reseller/subaccounts/'+c.id+'/keys','POST',{});setSecret(r.key);setNotice('Chaves anteriores revogadas. Copie a nova agora.');})}>Trocar chave</button></td></tr>)}</tbody></table></div>
 {!children.length&&<p className="small">Nenhuma subconta criada.</p>}
 </article>;
}
