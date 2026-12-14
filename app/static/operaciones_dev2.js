
"use strict";
const $=id=>document.getElementById(id), api="/api/operaciones";
const states=["Pendiente","Asignado","En Ruta","Finalizado","Liquidado"];
const colors=["#D97706","#2563EB","#059669","#1E3A8A","#6B7280"];
let token="", roles=[], requests=[], packages=[], selectedRequest=null, editId=null, top=[], candidates=[], baseAlternative=null, stateAction=null;
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money=x=>new Intl.NumberFormat("es-BO",{style:"currency",currency:"BOB"}).format(Number(x||0));
const byId=id=>requests.find(r=>r.id===id);
function notice(message,kind=""){const n=$("notice");n.hidden=false;n.className=kind;n.textContent=message;}
function hideNotice(){$("notice").hidden=true;}
function closeAll(){document.querySelectorAll("dialog[open]").forEach(d=>d.close());}
function logout(){closeAll();token="";roles=[];requests=[];$("workspace").hidden=true;$("login").hidden=false;$("logout").hidden=true;}
async function http(path,method="GET",data){
 const headers={"Accept":"application/json"};
 if(token)headers.Authorization="Bearer "+token;
 if(data!==undefined)headers["Content-Type"]="application/json";
 const res=await fetch(path,{method,headers,body:data===undefined?undefined:JSON.stringify(data)});
 const out=await res.json().catch(()=>({}));
 if(!res.ok){if(res.status===401 && token)logout();throw Error(typeof out.error==="object"?JSON.stringify(out.error):out.error||out.msg||"Error HTTP "+res.status);}
 return out;
}
function task(fn){return async e=>{e?.preventDefault();const button=e?.submitter||e?.currentTarget;const canDisable=button instanceof HTMLButtonElement;if(canDisable)button.disabled=true;try{hideNotice();await fn();}catch(err){const dialog=document.querySelector("dialog[open]:last-of-type");if(dialog){alert(err.message);}notice(err.message,"error");}finally{if(canDisable)button.disabled=false;}};}
$("loginForm").addEventListener("submit",task(async()=>{
 const f=Object.fromEntries(new FormData($("loginForm")));f.empresa_id=Number(f.empresa_id);
 const result=await http("/api/auth/login","POST",f);token=result.access_token;
 if(!token)throw Error("La API de inicio de sesión no devolvió el token de acceso.");
 roles=Array.isArray(result.roles)?result.roles:[];
 $("loginForm").reset();$("login").hidden=true;$("workspace").hidden=false;$("logout").hidden=false;
 await reload();
}));
$("logout").onclick=()=>{logout();notice("Sesión de operaciones cerrada.");};
function ticket(r){
 const s=r.servicio;const id=r.id;
 let actions="";
 if(r.estado==="Pendiente"&&!s)actions='<button class="small" data-action="top" data-id="'+id+'">Evaluar Top 3</button><button class="small outline" data-action="edit" data-id="'+id+'">Editar</button><button class="small outline" data-action="cancel" data-id="'+id+'">Cancelar</button>';
 if(r.estado==="Pendiente"&&s)actions='<button class="small" data-action="resume" data-id="'+id+'">Confirmar asignación existente</button><button class="small outline" data-action="cancel" data-id="'+id+'">Cancelar</button>';
 if(r.estado==="Asignado"&&s)actions='<button class="small" data-action="start" data-id="'+id+'">Iniciar ruta</button><button class="small outline" data-action="cancel" data-id="'+id+'">Cancelar</button>';
 if(r.estado==="En Ruta"&&s)actions='<button class="small" data-action="finish" data-id="'+id+'">Finalizar</button>';
 if(r.estado==="Finalizado"&&s)actions='<button class="small" data-action="bill" data-id="'+id+'">'+(roles.includes("Administrador")?"Conciliar y liquidar":"Conciliar")+'</button>';
 if(s&&roles.includes("Administrador")&&["Asignado","En Ruta","Finalizado"].includes(r.estado))actions+='<button class="small outline" data-action="override" data-id="'+id+'">Autorizar excepción</button>';
 return '<article class="ticket"><div class="rowx"><span class="mono muted">#'+id+'</span><strong>'+esc(r.pasajeros)+' pax</strong></div><h3>'+esc(r.cliente_nombre||"Cliente sin registrar")+'</h3><p>'+esc(r.paquete)+'</p><p class="muted">'+esc(r.hotel_nombre)+' · '+esc(new Date(r.salida).toLocaleString("es-BO"))+'</p>'+(s?'<p><b>'+money(s.costo_estimado)+'</b><br>Vehículo #'+s.vehiculo_id+' · Chofer #'+s.chofer_id+'</p><p class="muted">Km: '+esc(s.odometro_inicial??"—")+' → '+esc(s.odometro_final??"—")+'</p>':'')+'<div class="actions">'+actions+'</div></article>';
}
async function reload(){
 [requests,packages]=await Promise.all([http(api+"/solicitudes"),http(api+"/paquetes")]);
 $("board").innerHTML=states.map((state,i)=>{const items=requests.filter(r=>r.estado===state);return '<section class="column" style="--state:'+colors[i]+'"><div class="column-head"><strong>'+state+'</strong><span class="count">'+items.length+'</span></div>'+items.map(ticket).join("")+(items.length?"":'<p class="muted">Sin solicitudes</p>')+'</section>'}).join("");
 $("cancelled").innerHTML=requests.filter(r=>r.estado==="Cancelado").map(ticket).join("")||'<p class="muted">Sin cancelaciones.</p>';
}
$("refresh").onclick=task(reload);
const localDate=v=>{const d=new Date(v);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);};
function formRequest(r){
 editId=r?.id||null;
 const f=$("requestForm");f.reset();f.elements.paquete_id.innerHTML='<option value="">Seleccione paquete</option>'+packages.map(p=>'<option value="'+p.id+'">'+esc(p.nombre)+'</option>').join("");
 if(!packages.length)notice("No hay paquetes activos en el catálogo; solicite al equipo que registre uno.","error");
 $("requestTitle").textContent=r?"Editar solicitud":"Nueva solicitud";
 if(r)for(const e of f.elements){if(e.name&&r[e.name]!=null)e.value=["salida","retorno"].includes(e.name)?localDate(r[e.name]):r[e.name];}
 $("requestDialog").showModal();
}
$("new").onclick=task(()=>formRequest(null));
$("requestForm").addEventListener("submit",task(async()=>{
 const d=Object.fromEntries(new FormData($("requestForm")));
 for(const k of ["paquete_id","pasajeros","personas_derecho_viatico","hotel_latitud","hotel_longitud"])d[k]=Number(d[k]);
 for(const k of ["salida","retorno"])d[k]=new Date(d[k]).toISOString();
 await http(api+"/solicitudes"+(editId?"/"+editId:""),editId?"PUT":"POST",d);
 $("requestDialog").close();await reload();notice("Solicitud guardada.","ok");
}));
async function evaluate(r){
 selectedRequest=r;top=await http(api+"/solicitudes/"+r.id+"/alternativas","POST",{});
 $("topSummary").textContent=(r.cliente_nombre||"Solicitud #"+r.id)+" · "+r.paquete+" · "+r.pasajeros+" pasajeros";
 $("options").innerHTML=top.map((o,i)=>'<section class="option"><span class="badge-rank">Alternativa '+(i+1)+'</span><h3 class="mono" style="margin-top:12px">'+esc(o.placa)+'</h3><p>'+esc(o.chofer)+' · '+esc(o.capacidad)+' plazas</p><div class="price">'+money(o.costo_estimado)+'</div>'+Object.entries(o.costo_desglosado||{}).map(([k,v])=>'<div class="cost"><span>'+esc(k.replaceAll("_"," "))+'</span><span>'+money(v)+'</span></div>').join("")+'<p class="muted">'+esc(o.justificacion_ranking)+'</p><div class="actions"><button data-top="confirm" data-index="'+i+'">Confirmar asignación</button><button class="secondary" data-top="sub" data-index="'+i+'">Sustituir</button></div></section>').join("")||'<p>No hay combinaciones elegibles. Revise flota, documentos vigentes, capacidad y disponibilidad.</p>';
 $("topDialog").showModal();
}
async function assign(data){await http(api+"/solicitudes/"+selectedRequest.id+"/asignar","POST",data);closeAll();await reload();notice("Servicio asignado correctamente.","ok");}
$("options").addEventListener("click",async e=>{
 const b=e.target.closest("[data-top]");if(!b)return;b.disabled=true;
 try{const a=top[Number(b.dataset.index)];if(b.dataset.top==="confirm"){await assign({alternativa_id:a.alternativa_id});return;}
 baseAlternative=a;candidates=(await http(api+"/solicitudes/"+selectedRequest.id+"/candidatos")).filter(c=>c.vehiculo_id!==a.vehiculo_id||c.chofer_id!==a.chofer_id);
 if(!candidates.length)throw Error("No hay otras combinaciones elegibles.");
 const f=$("subForm");f.reset();f.elements.candidate.innerHTML=candidates.map((c,i)=>'<option value="'+i+'">'+esc(c.placa)+' · '+esc(c.chofer)+' · '+money(c.costo_estimado)+'</option>').join("");$("subCost").textContent=money(candidates[0].costo_estimado);$("topDialog").close();$("subDialog").showModal();
 }catch(err){alert(err.message);}finally{b.disabled=false;}
});
$("subForm").elements.candidate.onchange=e=>{$("subCost").textContent=money(candidates[Number(e.target.value)].costo_estimado);};
$("subForm").addEventListener("submit",task(async()=>{
 const f=$("subForm");const c=candidates[Number(f.elements.candidate.value)];const motivo=f.elements.motivo.value.trim();
 if(!motivo)throw Error("Escriba la justificación.");
 await assign({alternativa_id:baseAlternative.alternativa_id,vehiculo_id:c.vehiculo_id,chofer_id:c.chofer_id,motivo_sustitucion:motivo});
}));
function odoVisibility(){const f=$("stateForm");const dest=stateAction.action==="override"?f.elements.estado.value:stateAction.dest;const need=["En Ruta","Finalizado"].includes(dest);$("odoLabel").hidden=!need;f.elements.odometro.required=need;}
function openState(r,action){
 stateAction={r,action,dest:({start:"En Ruta",finish:"Finalizado",cancel:"Cancelado",override:"Asignado",resume:"Asignado"})[action]};const f=$("stateForm");f.reset();
 $("stateTitle").textContent=({start:"Registrar odómetro inicial",finish:"Registrar odómetro final",cancel:"Cancelar solicitud",override:"Autorizar excepción",resume:"Confirmar asignación"})[action];
 $("targetLabel").hidden=action!=="override";$("reasonLabel").hidden=!["cancel","override"].includes(action);f.elements.motivo.required=["cancel","override"].includes(action);odoVisibility();$("stateDialog").showModal();
}
$("stateForm").elements.estado.onchange=odoVisibility;
$("stateForm").addEventListener("submit",task(async()=>{
 const {r,action,dest}=stateAction;const f=$("stateForm");const motivo=f.elements.motivo.value.trim();
 if(["cancel","override"].includes(action)&&!motivo)throw Error("Escriba un motivo.");
 if(action==="cancel"){await http(api+"/solicitudes/"+r.id+"/cancelar","POST",{motivo});}
 else{const estado=action==="override"?f.elements.estado.value:dest;const d={estado,motivo,cancelacion_retroceso:action==="override"};
 if(["En Ruta","Finalizado"].includes(estado)){if(f.elements.odometro.value==="")throw Error("El odómetro es obligatorio.");d.odometro=Number(f.elements.odometro.value);}
 await http(api+"/servicios/"+r.servicio.id+"/estado","POST",d);}
 $("stateDialog").close();await reload();notice("Estado actualizado.","ok");
}));
$("board").addEventListener("click",async e=>{
 const b=e.target.closest("[data-action]");if(!b)return;b.disabled=true;try{hideNotice();const r=byId(Number(b.dataset.id));const action=b.dataset.action;
 if(action==="edit")formRequest(r);else if(action==="top")await evaluate(r);else if(action==="bill"){
 if(!confirm("¿Conciliar los gastos del servicio?"))return;
 const l=await http(api+"/servicios/"+r.servicio.id+"/liquidacion","POST",{});
 if(roles.includes("Administrador")&&!l.cerrado&&confirm("Total "+money(l.monto_total)+". ¿Cerrar liquidación de forma definitiva?"))await http(api+"/liquidaciones/"+l.id+"/cerrar","POST",{});
 await reload();notice("Liquidación consultada/actualizada.","ok");}else openState(r,action);
 }catch(err){notice(err.message,"error");}finally{b.disabled=false;}
});
document.querySelectorAll("[data-close]").forEach(b=>b.onclick=()=>$(b.dataset.close).close());

