const fs=require('node:fs'),assert=require('node:assert/strict');
const q=process.env.q;
const {JSDOM}=require(q+'/dl/frp-0.72.1/web/node_modules/jsdom');
const r=q+'/tools/feeds/luci/modules/luci-base/htdocs/luci-static/resources/';
const read=n=>fs.readFileSync(n,'utf8');
const base=read(q+'/latest').trim()+'/base/';
const dom=new JSDOM('<html><body><div id="maincontent"></div></body></html>',{url:'http://localhost/',runScripts:'outside-only',pretendToBeVisual:true});
const w=dom.window,d=w.document;
w.eval(read(r+'luci.js').replace('window.LuCI = LuCI;', 'window.LuCI = LuCI; window.baseclass=Class; window.dom=DOM;window.poll=Poll;window.view=View;'));
w.L=Object.create(w.LuCI.prototype);
w.E=w.dom.create.bind(w.dom);w._=s=>s;w.N_=(n,a,b)=>n==1?a:b;
w.eval(read(r+'cbi.js'));w._=s=>s;
let data={frps:{},luci:{}};
const current={'.name':'cfg001','.type':'init','.anonymous':true,'.index':0,enabled:'1',stdout:'1',stderr:'1',user:'frps',group:'frps',respawn:'1'};
const config={'.name':'common','.type':'conf','.anonymous':false,'.index':1,bind_port:'17000',kcp_bind_port:'17000',bind_addr:'0.0.0.0',admin_addr:'192.0.2.1',admin_port:'17500',admin_user:'admin',admin_pwd:'test-password',token:'test-token',authentication_method:'token',log_file:'console',log_level:'info',log_max_days:'3'};
data.frps={cfg001:current,common:config};
let running=true,tick;
w.rpc={declare:o=>async(...args)=>{
 if(o.object==='session')return true;
 if(o.object==='service')return {frps:{instances:{custom:{running}}}};
 if(o.method==='get')return w.JSON.parse(JSON.stringify(data[args[0]]||{}));
 if(o.method==='set'){Object.assign(data[args[0]][args[1]],args[2]);return 0}
 if(o.method==='delete'){for(const k of args[2])delete data[args[0]][args[1]][k];return 0}
 return {};
}};
w.fs={lines:async path=>read(base+path.slice(1)).trim().split('\n')};
w.session={getLocalData:()=>null,setLocalData:()=>{}};
w.L.Poll.add=fn=>{tick=fn;};
function mod(n){const C=w.Function(read(r+n+'.js')).call(w);return new C()}
(async()=>{
 w.uci=mod('uci');w.validation=mod('validation');w.ui=mod('ui');w.form=mod('form');w.widgets=mod('tools/widgets');
 let C=w.Function(read(base+'www/luci-static/resources/view/frps.js')).call(w);
 const html=await C.prototype.render.call({});
 d.body.append(html);
 const m=w.dom.findClassInstance(html);
 console.log('sections',m.children.length,'options',m.children[1].children.length,'controls',d.querySelectorAll('input,select').length);
 await tick();assert.match(d.getElementById('service_status').textContent,/ RUNNING/);
 running=false;await tick();assert.match(d.getElementById('service_status').textContent,/NOT RUNNING/);
 for(const k of ['admin_addr','admin_port','admin_pwd','admin_user','token','kcp_bind_port','bind_port','authentication_method']){
   const o=m.children[1].getOption(k);
   assert.equal(o.formvalue('common'),config[k],k);
 }
 const init=m.children[1].getOption('init').subsection;
 for(const k of ['enabled','user','group','respawn'])assert.equal(init.getOption(k).formvalue('cfg001'),current[k],k);
 assert.equal(m.children[1].getOption('admin_pwd').password,true);
 assert.equal(m.children[1].getOption('token').password,true);
 console.log('masked credentials, user/group, service toggle, polling, control and web fields OK');
 const get=k=>m.children[1].getOption(k);
 assert.notEqual(get('admin_port').validate('common','65536'),true);
 assert.notEqual(get('admin_pwd').validate('common',''),true);
 get('admin_port').getUIElement('common').setValue('17501');
 init.getOption('enabled').getUIElement('cfg001').setValue('0');
 await m.parse();
 console.log('staged',w.uci.get('frps','common','admin_port'),w.uci.get('frps','cfg001','enabled'));
 assert.equal(w.uci.get('frps','common','admin_port'),'17501');
 assert.equal(w.uci.get('frps','cfg001','enabled'),'0');
 await w.uci.save();
 assert.equal(config.admin_port,'17501');assert.equal(current.enabled,'0');
 assert.equal(config.token,'test-token');assert.equal(config.admin_pwd,'test-password');
 assert.equal(config.kcp_bind_port,'17000');assert.equal(Object.keys(data.frps).length,2);
 console.log('PASS LuCI real RC1 form.parse and uci.save with simulated RPC');
})().catch(e=>{console.error(e.stack);process.exitCode=1}).finally(()=>dom.window.close());
