import { mergeState } from "./merge";
export interface Env {
  BOT_TOKEN: string;
  TELEGRAM_WEBHOOK_SECRET: string;
  SUPABASE_URL: string;
  SUPABASE_SERVICE_ROLE_KEY: string;
  ADMIN_USERNAME: string;
  ADMIN_PASSWORD: string;
  GEMINI_API_KEY?: string;
  DB_CHANNEL_ID?: string;
  WEBAPP_URL?: string;
}

type AnyObj = Record<string, any>;
const DEFAULT_DB: AnyObj = {
  settings: {
    force_sub: true, sub_channel: "@emiroxg", force_phone: false,
    target_channel: "@emiroxg", news_channel: "@emiroxg",
    require_approval: false, maintenance: false, auto_news: true,
    news_hour_utc: 14, online_countdown_text: "⏳ بخش آنلاین GTA VI و نسخه PC به‌زودی منتشر می‌شوند!",
    webapp_url: "https://imanrevenge22-dot.github.io/gaming-ai-studio/gta-vi-database/"
  },
  users: {}, vehicles: {
    vitello: {name:"Pegassi Vitello",category:"سوپراسپرت",speed:"345 km/h",location_text:"وایس سیتی - بلوار اوشن درایو",car_photo:"https://images.unsplash.com/photo-1544636331-e26879cd4d9b?w=900",query:"?vehicle=vitello"},
    sfb1000: {name:"Nagasaki SFB 1000",category:"موتورسیکلت مسابقه‌ای",speed:"318 km/h",location_text:"بندر گلهورن - اسکله شمالی",car_photo:"https://images.unsplash.com/photo-1558981806-ec527fa84c39?w=900",query:"?vehicle=sfb1000"},
    tulip: {name:"Declasse '72 Tulip",category:"ماسل کلاسیک",speed:"255 km/h",location_text:"لئونیدا کیز - جاده ساحلی",car_photo:"https://images.unsplash.com/photo-1552519507-da3b142c6e3d?w=900",query:"?vehicle=tulip"},
    sanchez: {name:"Maibatsu Sanchez",category:"موتور کراس / آفرود",speed:"215 km/h",location_text:"کوهستان کالاگا - مسیر خاکی قله",car_photo:"https://images.unsplash.com/photo-1568772585407-9361f9bf3a87?w=900",query:"?vehicle=sanchez"}
  },
  cheats: [
    {id:"c1",platform:"PS5",title:"کاهش سطح تعقیب پلیس",code:"R1, R1, Circle, R2, Right, Left, Right, Left"},
    {id:"c2",platform:"PS5",title:"پر شدن جان و جلیقه ضدگلوله",code:"Circle, L1, Triangle, R2, X, Square, Circle, Right"},
    {id:"c3",platform:"Xbox",title:"کاهش سطح تعقیب پلیس",code:"RB, RB, B, RT, Right, Left, Right, Left"},
    {id:"c4",platform:"Xbox",title:"اسپاون موتور کراس Sanchez",code:"B, A, LB, B, B, LB, B, RB, RT, LT, LB, LB"}
  ],
  tutorials:[{id:"t1",title:"🎬 آموزش پولدار شدن سریع در ابتدای بازی",type:"link",content:"https://t.me/emiroxg",desc:"روش‌های کسب درآمد در ساعات اولیه بازی"}],
  votes:{}, posted_news_links:[], news_initialized_sources:[], last_news_date:""
};

const SNAPSHOTS = new WeakMap<AnyObj, AnyObj>();
function stateUrl(env: Env): string { return env.SUPABASE_URL.replace(/\/$/, "") + "/rest/v1/emix_bot_state"; }
async function readRow(env: Env): Promise<{state: AnyObj; updated_at: string|null} | undefined> {
  const r = await fetch(stateUrl(env) + "?id=eq.1&select=state,updated_at", {headers: dbHeaders(env)});
  if (!r.ok) throw new Error("Supabase read failed: " + r.status);
  const rows = await r.json() as Array<{state: AnyObj; updated_at: string|null}>;
  return rows[0];
}
async function loadDB(env: Env): Promise<AnyObj> {
  const db = (await readRow(env))?.state ?? structuredClone(DEFAULT_DB);
  for (const [k,v] of Object.entries(DEFAULT_DB)) if (db[k] === undefined) db[k] = structuredClone(v);
  db.settings ??= {};
  for (const [k,v] of Object.entries(DEFAULT_DB.settings)) if (db.settings[k] === undefined) db.settings[k] = v;
  SNAPSHOTS.set(db, structuredClone(db));
  return db;
}
// Only the changes made by this request are applied on top of the newest stored state.
// The write succeeds only if nobody else wrote since our read; otherwise we read and merge again.
async function saveDB(env: Env, db: AnyObj): Promise<void> {
  const mine = structuredClone(db);
  for (let attempt = 0; attempt < 8; attempt++) {
    const row = await readRow(env);
    const body = JSON.stringify({id:1, state:mergeState(SNAPSHOTS.get(db), mine, row?.state), updated_at:new Date().toISOString()});
    const filter = row?.updated_at ? "eq." + encodeURIComponent(row.updated_at) : "is.null";
    const r = await fetch(stateUrl(env) + (row ? "?id=eq.1&updated_at=" + filter : ""), {method: row ? "PATCH" : "POST", headers:{...dbHeaders(env), "Content-Type":"application/json", "Prefer":"return=representation"}, body});
    if (r.ok && (await r.json() as unknown[]).length) { SNAPSHOTS.set(db, mine); return; }
    if (!r.ok && r.status !== 409) throw new Error("Supabase write failed: " + r.status + " " + await r.text());
    await new Promise(resolve => setTimeout(resolve, 50 + Math.random() * 200 * (attempt + 1)));
  }
  throw new Error("Supabase write failed: too many concurrent writes");
}
function dbHeaders(env: Env): HeadersInit {
  const key = env.SUPABASE_SERVICE_ROLE_KEY;
  const headers: Record<string, string> = {"apikey": key};
  // New sb_secret_ keys are API keys, not JWTs; legacy service_role keys remain Bearer tokens.
  if (!key.startsWith("sb_secret_")) headers["Authorization"] = "Bearer " + key;
  return headers;
}
async function tg(env: Env, method: string, body: AnyObj): Promise<any> {
  const r = await fetch("https://api.telegram.org/bot"+env.BOT_TOKEN+"/"+method,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const data = await r.json() as AnyObj;
  if (!data.ok) throw new Error("Telegram "+method+": "+(data.description || "unknown error"));
  return data.result;
}
const mainKeyboard = (db:AnyObj) => ({keyboard:[
  [{text:"🗺️ مینی‌اپ نقشه تعاملی GTA VI",web_app:{url:db.settings.webapp_url}}],
  [{text:"🚘 گالری ماشین‌ها و مکان‌ها"},{text:"📸 ارسال عکس به چنل"}],
  [{text:"🎮 کد تقلب‌ها (Cheats)"},{text:"🎓 آموزش‌های بازی"}],
  [{text:"📰 اخبار و آنلاین"},{text:"🎁 دعوت دوستان"},{text:"💬 پشتیبانی"}]
],resize_keyboard:true});
const inline = (rows:any[][]) => ({inline_keyboard:rows});
const esc = (s:any) => String(s ?? "").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]!));
async function send(env:Env, chat_id:number|string, text:string, reply_markup?:AnyObj, extra:AnyObj={}) {
  return tg(env,"sendMessage",{chat_id,text,parse_mode:"HTML",...(reply_markup?{reply_markup}:{}),...extra});
}
async function answerCb(env:Env,id:string,text="",show_alert=false) {
  return tg(env,"answerCallbackQuery",{callback_query_id:id,text,show_alert});
}
function isAdmin(env:Env, user:AnyObj, db:AnyObj) {
  const idMatch=Boolean(db.admin?.user_id && String(db.admin.user_id)===String(user?.id));
  return idMatch;
}
function hasAdminUsername(env:Env,user:AnyObj):boolean {
  const username=String(user.username||"").replace(/^@/,"").toLowerCase();
  const configured=String(env.ADMIN_USERNAME||"").replace(/^@/,"").toLowerCase();
  return username==="imanoffice" || Boolean(configured && username===configured);
}
function category(item:AnyObj):string {
  const s=[item.name,item.type,item.description].join(" ").toLowerCase();
  if (/(motorcycle|motorbike|scooter|bike|manchez|avarus|daemon|carbon rs|bati|faggio|sanchez|nagasaki|dirt bike|chopper|موتور)/.test(s)) return "moto";
  if (/(boat|dinghy|jet ski|seashark|yacht|tug|marquis|watercraft|helicopter|plane|aircraft|volatus|maverick|frogger|buzzard|hydra|قایق|هواپیما)/.test(s)) return "other";
  return "car";
}
async function siteVehicles():Promise<AnyObj[]> {
  const u="https://raw.githubusercontent.com/imanrevenge22-dot/gaming-ai-studio/main/gta-vi-database/safe-map-data.json";
  const r=await fetch(u,{cf:{cacheTtl:300,cacheEverything:true}});
  if (!r.ok) throw new Error("vehicle database unavailable");
  const payload=await r.json() as AnyObj;
  const records=payload.locations || payload.places || [];
  return records.filter((x:AnyObj)=>x && x.kind==="vehicle" && x.id).sort((a:AnyObj,b:AnyObj)=>String(a.name||"").localeCompare(String(b.name||"")));
}
async function start(env:Env, db:AnyObj, msg:AnyObj) {
  const u=msg.from, uid=String(u.id);
  if (!db.users[uid]) {
    db.users[uid]={name:u.first_name||"",username:u.username||"",phone:"",banned:false,refs:0,referred_by:"",registered_at:new Date().toISOString(),last_active_at:new Date().toISOString()};
    const ref=String(msg.text||"").split(" ")[1]||"";
    if (ref && ref!==uid && db.users[ref]) {db.users[uid].referred_by=ref;db.users[ref].refs=(db.users[ref].refs||0)+1;}
  } else {db.users[uid].name=u.first_name||db.users[uid].name;db.users[uid].username=u.username||"";db.users[uid].last_active_at=new Date().toISOString();}
  await saveDB(env,db);
  const welcome="🎮 <b>به ربات EmiX.VI خوش آمدی!</b>\n\nمرجع گالری ماشین‌ها، مکان‌ها، آموزش‌ها و اخبار GTA VI.";
  await send(env,msg.chat.id,welcome,mainKeyboard(db));
}
async function handleMessage(env:Env,db:AnyObj,msg:AnyObj) {
  const user=msg.from||{}, uid=String(user.id||"");
  if (!uid || user.is_bot) return;
  if (!db.users[uid]) db.users[uid]={name:user.first_name||"",username:user.username||"",phone:"",banned:false,refs:0,referred_by:"",registered_at:new Date().toISOString(),last_active_at:new Date().toISOString()};
  else db.users[uid].last_active_at=new Date().toISOString();
  if (db.users[uid].banned) {await send(env,msg.chat.id,"⛔ حساب شما توسط مدیریت مسدود شده است.");return;}
  const text=String(msg.text||"").trim();
  if (text.startsWith("/start")) {await start(env,db,msg);return;}
  if (text.startsWith("/panel") || text==="پنل" || text==="پنل مدیریت") {
    if (!hasAdminUsername(env,user) && !isAdmin(env,user,db)) {await send(env,msg.chat.id,"⛔ دسترسی مدیریت ندارید.");return;}
    db.adminLogin ??={};
    db.adminLogin[uid]="username";
    await saveDB(env,db);
    await send(env,msg.chat.id,"🔐 نام کاربری مدیریت را وارد کنید.");
    return;
  }
  if (db.settings.maintenance && !hasAdminUsername(env,user) && !isAdmin(env,user,db)) {await send(env,msg.chat.id,"🛠 ربات در حال به‌روزرسانی است.");return;}
  if (db.settings.force_sub) {
    const channel=String(db.settings.sub_channel||"@emiroxg").replace(/^@/,"");
    try {
      const m=await tg(env,"getChatMember",{chat_id:"@"+channel,user_id:Number(uid)});
      if (!["member","administrator","creator"].includes(m.status)) throw new Error("not joined");
    } catch {
      await send(env,msg.chat.id,"🔒 ابتدا در کانال زیر عضو شو و سپس تأیید عضویت را بزن.",inline([[{text:"📢 عضویت در کانال",url:"https://t.me/"+channel}],[{text:"✅ عضو شدم",callback_data:"check_sub"}]]));
      return;
    }
  }
  if (db.settings.force_phone && !db.users[uid].phone) {
    if (msg.contact && String(msg.contact.user_id)===uid) {db.users[uid].phone=msg.contact.phone_number;await saveDB(env,db);}
    else {await send(env,msg.chat.id,"📱 برای ادامه، شماره تماس خودت را با دکمه زیر تأیید کن.",{keyboard:[[{text:"📱 ارسال شماره",request_contact:true}]],resize_keyboard:true});return;}
  }
  if (db.adminLogin?.[uid]==="username") {
    if (text.replace(/^@/,"").toLowerCase()===String(env.ADMIN_USERNAME||"").replace(/^@/,"").toLowerCase() || text.replace(/^@/,"").toLowerCase()==="imanoffice") {db.adminLogin[uid]="password";await saveDB(env,db);await send(env,msg.chat.id,"🔑 رمز پنل مدیریت را وارد کن.");}
    else await send(env,msg.chat.id,"❌ نام کاربری مدیریت اشتباه است.");
    return;
  }
  if (db.adminLogin?.[uid]==="password") {
    try { await tg(env,"deleteMessage",{chat_id:msg.chat.id,message_id:msg.message_id}); } catch {}
    db.adminAttempts??={};
    const attempt=db.adminAttempts[uid]??{count:0,until:0};
    if (attempt.until>Date.now()) {delete db.adminLogin[uid];await send(env,msg.chat.id,"⛔ ورود موقتاً قفل است. بعداً دوباره تلاش کن.");return;}
    if (env.ADMIN_PASSWORD && text===env.ADMIN_PASSWORD) delete db.adminAttempts[uid];
    else {attempt.count++;if(attempt.count>=5){attempt.count=0;attempt.until=Date.now()+900000;}db.adminAttempts[uid]=attempt;}
    if (env.ADMIN_PASSWORD && text===env.ADMIN_PASSWORD) {db.admin={user_id:uid,username:String(user.username||"").replace(/^@/,"").toLowerCase(),chat_id:msg.chat.id,authenticated_at:new Date().toISOString()};delete db.adminLogin[uid];await saveDB(env,db);await adminPanel(env,db,msg.chat.id);}
    else await send(env,msg.chat.id,"❌ رمز مدیریت اشتباه است.");
    return;
  }
  if (isAdmin(env,user,db) && db.adminInput?.[uid]) {
    const action=db.adminInput[uid]; delete db.adminInput[uid];
    if (action==="sub_ch") db.settings.sub_channel=text;
    if (action==="news_ch") db.settings.news_channel=text;
    if (action==="target_ch") db.settings.target_channel=text;
    if (action==="webapp") db.settings.webapp_url=text;
    if (action==="countdown") db.settings.online_countdown_text=text;
    if (action==="ban") {db.users[text]??={name:"کاربر",banned:true};db.users[text].banned=!db.users[text].banned;}
    await saveDB(env,db); await adminPanel(env,db,msg.chat.id); return;
  }
  if (text==="🚘 گالری ماشین‌ها و مکان‌ها") {await galleryMenu(env,db,msg.chat.id);return;}
  if (text==="🎮 کد تقلب‌ها (Cheats)") {await cheatsMenu(env,db,msg.chat.id);return;}
  if (text==="🎓 آموزش‌های بازی") {await tutorialsMenu(env,db,msg.chat.id);return;}
  if (text==="📰 اخبار و آنلاین") {await send(env,msg.chat.id,"📰 <b>وضعیت بخش آنلاین و اخبار GTA VI</b>\n━━━━━━━━━━━━━━━━━━\n"+esc(db.settings.online_countdown_text)+"\n\n📡 اخبار فارسی در کانال "+esc(db.settings.news_channel)+" منتشر می‌شود.");return;}
  if (text==="🎁 دعوت دوستان") {
    const me=await tg(env,"getMe",{});
    const refs=db.users[uid].refs||0;
    await send(env,msg.chat.id,"🎁 <b>سیستم دعوت دوستان EmiX.VI</b>\n\n👥 دعوت‌های موفق: <b>"+refs+"</b>\n\n🔗 لینک اختصاصی:\n<code>https://t.me/"+me.username+"?start="+uid+"</code>");
    return;
  }
  if (text==="💬 پشتیبانی") {db.supportWaiting ??={};db.supportWaiting[uid]=true;await saveDB(env,db);await send(env,msg.chat.id,"✍️ پیام خود را بنویس تا برای مدیریت ارسال شود.");return;}
  if (db.supportWaiting?.[uid]) {
    delete db.supportWaiting[uid]; await saveDB(env,db);
    if (db.admin?.chat_id) await send(env,db.admin.chat_id,"📩 <b>پیام پشتیبانی</b>\n👤 "+esc(user.first_name)+" (<code>"+uid+"</code>)\n\n"+esc(text),inline([[{text:"✍️ پاسخ (در نسخه بعدی)",callback_data:"adm_reply:"+uid}]]));
    await send(env,msg.chat.id,"✅ پیام شما برای مدیریت ارسال شد."); return;
  }
  if (text==="📸 ارسال عکس به چنل") {db.submitWaiting??={};db.submitWaiting[uid]="photo";await saveDB(env,db);await send(env,msg.chat.id,"📸 عکس خود را ارسال کن تا در مرحله بعد عنوان و توضیح را اضافه کنیم.");return;}
  if (text==="پنل مدیریت") {await adminPanel(env,db,msg.chat.id);return;}
  if (msg.contact) {db.users[uid].phone=msg.contact.phone_number;await saveDB(env,db);await send(env,msg.chat.id,"✅ شماره تماس ثبت شد.",mainKeyboard(db));return;}
  if (text) await send(env,msg.chat.id,"از دکمه‌های منو استفاده کن یا /start را بزن.",mainKeyboard(db));
  await saveDB(env,db);
}
async function galleryMenu(env:Env,db:AnyObj,chat:number) {
  await send(env,chat,"🚘 <b>گالری خودروها و وسایل نقلیه GTA VI</b>\n\nدسته‌بندی را انتخاب کن:",inline([[{text:"🚘 ماشین‌ها",callback_data:"vehpg:car:0"},{text:"🏍️ موتورها",callback_data:"vehpg:moto:0"}],[{text:"🚤 سایر وسایل",callback_data:"vehpg:other:0"},{text:"🌐 همه وسایل",callback_data:"vehpg:all:0"}],[{text:"🗺️ باز کردن نقشه سایت",url:db.settings.webapp_url.replace(/\/$/,"")+"/map.html"}]]));
}
async function galleryPage(env:Env,db:AnyObj,chat:number,cat:string,page:number) {
  let all=await siteVehicles(); const items=cat==="all"?all:all.filter(x=>category(x)===cat);
  const per=8,total=Math.max(1,Math.ceil(items.length/per));page=Math.max(0,Math.min(page,total-1));
  const rows=items.slice(page*per,(page+1)*per).map(x=>[{text:(category(x)==="moto"?"🏍️ ":category(x)==="other"?"🚤 ":"🚘 ")+String(x.name||"وسیله").slice(0,48),callback_data:"vehdb:"+String(x.id)}]);
  const nav:any[]=[];if(page>0)nav.push({text:"⬅️ قبلی",callback_data:"vehpg:"+cat+":"+(page-1)});nav.push({text:(page+1)+"/"+total,callback_data:"veh_noop"});if(page+1<total)nav.push({text:"بعدی ➡️",callback_data:"vehpg:"+cat+":"+(page+1)});
  rows.push(nav);rows.push([{text:"🔙 دسته‌بندی‌ها",callback_data:"browse_vehicles"}]);
  await send(env,chat,"🚘 <b>گالری "+({all:"همه وسایل",car:"ماشین‌ها",moto:"موتورها",other:"سایر وسایل"} as AnyObj)[cat]+"</b>\n📦 تعداد: "+items.length+" از "+all.length,inline(rows));
}
async function adminStats(env:Env,db:AnyObj,chat:number) {
  const users=Object.values(db.users||{}) as AnyObj[];
  const now=Date.now(),dayStart=new Date();dayStart.setUTCHours(0,0,0,0);
  const today=dayStart.getTime(),week=now-7*24*60*60*1000;
  const monthStart=new Date();monthStart.setUTCDate(1);monthStart.setUTCHours(0,0,0,0);
  const month=monthStart.getTime();
  const stamp=(v:any)=>{const n=Date.parse(String(v||""));return Number.isFinite(n)?n:0;};
  const activeToday=users.filter(u=>stamp(u.last_active_at)>=today).length;
  const activeWeek=users.filter(u=>stamp(u.last_active_at)>=week).length;
  const newToday=users.filter(u=>stamp(u.registered_at)>=today).length;
  const newWeek=users.filter(u=>stamp(u.registered_at)>=week).length;
  const activeMonth=users.filter(u=>stamp(u.last_active_at)>=month).length;
  const newMonth=users.filter(u=>stamp(u.registered_at)>=month).length;
  const days:string[]=[];
  for(let i=6;i>=0;i--){const d=new Date(now);d.setUTCHours(0,0,0,0);d.setUTCDate(d.getUTCDate()-i);const next=d.getTime()+86400000;const n=users.filter(u=>stamp(u.registered_at)>=d.getTime()&&stamp(u.registered_at)<next).length;days.push("▫️ "+d.toLocaleDateString("fa-IR",{timeZone:"UTC",weekday:"short",day:"numeric"})+": <b>"+n+"</b>");}
  const known=users.filter(u=>stamp(u.registered_at)>0).length;
  const text="📊 <b>آمار کاربران EmiX.VI</b>\n━━━━━━━━━━━━━━━━━━\n👥 کل کاربران ثبت‌شده: <b>"+users.length+"</b>\n🟢 فعال امروز: <b>"+activeToday+"</b>\n🟢 فعال در ۷ روز اخیر: <b>"+activeWeek+"</b>\n🟢 فعال در ماه جاری: <b>"+activeMonth+"</b>\n\n🆕 عضو جدید امروز: <b>"+newToday+"</b>\n🆕 عضو جدید در ۷ روز اخیر: <b>"+newWeek+"</b>\n🆕 عضو جدید در ماه جاری: <b>"+newMonth+"</b>\n\n📈 <b>روند ثبت‌نام ۷ روز اخیر</b>\n"+days.join("\n")+"\n\nℹ️ تاریخ عضویت برای "+known+" کاربر از زمان فعال‌شدن آمار ثبت شده؛ کاربران قدیمی ممکن است تاریخ عضویت تاریخی نداشته باشند.";
  await send(env,chat,text,inline([[{text:"🔄 به‌روزرسانی آمار",callback_data:"adm_stats"},{text:"🔙 بازگشت به پنل",callback_data:"adm_home"}]]));
}
async function adminUsers(env:Env,db:AnyObj,chat:number,page=0) {
  const entries=Object.entries(db.users||{}) as [string,AnyObj][];
  const per=8,total=Math.max(1,Math.ceil(entries.length/per));
  page=Math.max(0,Math.min(page,total-1));
  const rows:any[][]=[];
  for(const [id,u] of entries.slice(page*per,(page+1)*per)) {
    const name=String(u.name||"کاربر").slice(0,24);
    const username=u.username?" @"+String(u.username):"";
    rows.push([{text:(u.banned?"🔴 ":"🟢 ")+name+username,callback_data:"adm_user:"+id}]);
  }
  const nav:any[]=[];
  if(page>0)nav.push({text:"⬅️ قبلی",callback_data:"adm_users:"+String(page-1)});
  nav.push({text:(page+1)+"/"+total,callback_data:"adm_users_noop"});
  if(page+1<total)nav.push({text:"بعدی ➡️",callback_data:"adm_users:"+String(page+1)});
  rows.push(nav);
  rows.push([{text:"🔙 بازگشت به پنل",callback_data:"adm_home"}]);
  await send(env,chat,"👥 <b>مدیریت کاربران</b>\nتعداد کل: <b>"+entries.length+"</b>\nبرای مشاهده جزئیات و مسدود/آزاد کردن، روی کاربر بزن:",inline(rows));
}
async function adminUserDetail(env:Env,db:AnyObj,chat:number,id:string) {
  const u=db.users?.[id];
  if(!u){await send(env,chat,"کاربر پیدا نشد.");return;}
  const text="👤 <b>جزئیات کاربر</b>\n━━━━━━━━━━━━━━━━━━\nنام: "+esc(u.name||"ثبت نشده")+"\nیوزرنیم: "+(u.username?"@"+esc(u.username):"ندارد")+"\nشناسه: <code>"+esc(id)+"</code>\nشماره: "+esc(u.phone||"ثبت نشده")+"\nوضعیت: "+(u.banned?"🔴 مسدود":"🟢 فعال")+"\nتاریخ عضویت: "+esc(u.registered_at||"نامشخص")+"\nآخرین فعالیت: "+esc(u.last_active_at||"نامشخص")+"\nدعوت موفق: "+Number(u.refs||0);
  await send(env,chat,text,inline([[{text:u.banned?"✅ رفع مسدودی":"🚫 مسدود کردن",callback_data:"adm_user_toggle:"+id}],[{text:"🔙 فهرست کاربران",callback_data:"adm_users:0"}]]));
}
async function adminPanel(env:Env,db:AnyObj,chat:number) {
  const s=db.settings;
  const text="🔐 <b>پنل مدیریت EmiX.VI</b>\n👥 کاربران: "+Object.keys(db.users).length+" | 🚘 خودروهای پیش‌فرض: "+Object.keys(db.vehicles).length+"\n\n📢 جوین اجباری: "+(s.force_sub?"روشن":"خاموش")+"\n📱 قفل شماره: "+(s.force_phone?"روشن":"خاموش")+"\n📰 خبر خودکار: "+(s.auto_news?"روشن":"خاموش")+"\n🛠 تعمیرات: "+(s.maintenance?"فعال":"غیرفعال");
  await send(env,chat,text,inline([
    [{text:"📢 تغییر جوین اجباری",callback_data:"adm_ask:sub_ch"},{text:"📱 قفل شماره",callback_data:"adm_tog:force_phone"}],
    [{text:"🛡 تأیید پست",callback_data:"adm_tog:require_approval"},{text:"🌐 لینک مینی‌اپ",callback_data:"adm_ask:webapp"}],
    [{text:"🚘 مدیریت خودروها",callback_data:"adm_veh_menu"},{text:"🎮 مدیریت چیت‌ها",callback_data:"adm_cheat_menu"}],
    [{text:"🎓 مدیریت آموزش‌ها",callback_data:"adm_tut_menu"},{text:"📰 خبر خودکار",callback_data:"adm_tog:auto_news"}],
    [{text:"👥 مدیریت کاربران",callback_data:"adm_users:0"},{text:"📊 آمار کاربران",callback_data:"adm_stats"}],
    [{text:"📰 ارسال فوری اخبار",callback_data:"adm_news_now"}],
    [{text:"⏳ متن وضعیت آنلاین",callback_data:"adm_ask:countdown"},{text:"🚫 مسدودسازی کاربر",callback_data:"adm_ask:ban"}],
    [{text:"🛠 تعمیرات",callback_data:"adm_tog:maintenance"},{text:"🔒 خروج",callback_data:"adm_lock"}]
  ]));
}
async function handleCallback(env:Env,db:AnyObj,q:AnyObj) {
  const data=String(q.data||""), user=q.from, chat=q.message?.chat?.id;
  const uid=String(user?.id||"");if(uid&&db.users[uid])db.users[uid].last_active_at=new Date().toISOString();
  if (db.users[uid]?.banned && !isAdmin(env,user,db)) {await answerCb(env,q.id,"⛔ حساب شما مسدود است.",true);return;}
  if (db.settings.maintenance && !hasAdminUsername(env,user) && !isAdmin(env,user,db)) {await answerCb(env,q.id,"🛠 ربات در حال تعمیرات است.",true);return;}
  if (data==="check_sub") {
    const ch=String(db.settings.sub_channel||"@emiroxg");
    try {const m=await tg(env,"getChatMember",{chat_id:ch,user_id:user.id});if(["member","administrator","creator"].includes(m.status)){await answerCb(env,q.id,"عضویت تأیید شد.");await send(env,chat,"✅ دسترسی فعال شد.",mainKeyboard(db));}else await answerCb(env,q.id,"هنوز عضو کانال نیستی.",true);} catch {await answerCb(env,q.id,"عضویت قابل بررسی نیست؛ کانال و دسترسی ربات را بررسی کن.",true);}return;
  }
  if (data==="browse_vehicles") {await galleryMenu(env,db,chat);await answerCb(env,q.id);return;}
  if (data.startsWith("vehpg:")) {const [,cat,p]=data.split(":");await galleryPage(env,db,chat,cat,Number(p)||0);await answerCb(env,q.id);return;}
  if (data==="veh_noop") {await answerCb(env,q.id);return;}
  if (data.startsWith("vehdb:")) {
    const id=data.slice(6);const items=await siteVehicles();const v=items.find(x=>String(x.id)===id);
    if(!v){await answerCb(env,q.id,"وسیله پیدا نشد.",true);return;}
    const base=String(db.settings.webapp_url).replace(/\/$/,"");
    const txt="🚘 <b>"+esc(v.name)+"</b>\n━━━━━━━━━━━━━━━━━━\n🏷 دسته: "+({car:"ماشین",moto:"موتور",other:"سایر"} as AnyObj)[category(v)]+"\n🚗 نوع: "+esc(v.type||"وسیله نقلیه")+"\n📍 منطقه: "+esc(v.region||"ثبت نشده")+"\n📝 توضیحات: "+esc(String(v.description||"").slice(0,700))+"\n🧭 مختصات: "+esc(v.x)+" ، "+esc(v.y);
    await send(env,chat,txt,inline([[{text:"📍 نمایش روی نقشه",url:base+"/map.html?vehicle="+encodeURIComponent(id)}],[{text:"🔙 بازگشت",callback_data:"browse_vehicles"}]]));
    await answerCb(env,q.id);return;
  }
  if(data==="menu_cheats"){await cheatsMenu(env,db,chat);await answerCb(env,q.id);return;}
  if(data.startsWith("cheats:")){const p=data.split(":")[1];const list=db.cheats.filter((x:AnyObj)=>String(x.platform).toLowerCase()===p.toLowerCase());await send(env,chat,list.length?"🎮 <b>کدهای "+esc(p)+"</b>\n\n"+list.map((x:AnyObj)=>"🔹 <b>"+esc(x.title)+"</b>\n<code>"+esc(x.code)+"</code>").join("\n\n"):"هنوز کدی ثبت نشده.");await answerCb(env,q.id);return;}
  if(data==="menu_tutorials"){await tutorialsMenu(env,db,chat);await answerCb(env,q.id);return;}
  if(data.startsWith("tut:")){const t=db.tutorials.find((x:AnyObj)=>x.id===data.slice(4));if(!t){await answerCb(env,q.id,"آموزش پیدا نشد.",true);return;}if(t.type==="link")await send(env,chat,"🎓 "+esc(t.title)+"\n"+esc(t.content));else await tg(env,"sendVideo",{chat_id:chat,video:t.content,caption:esc(t.title)+"\n"+esc(t.desc||""),parse_mode:"HTML"});await answerCb(env,q.id);return;}
  if(data==="menu_news"){await send(env,chat,"📰 <b>وضعیت آنلاین و اخبار GTA VI</b>\n"+esc(db.settings.online_countdown_text)+"\n\nاخبار در "+esc(db.settings.news_channel)+" منتشر می‌شود.");await answerCb(env,q.id);return;}
  if(data.startsWith("adm_users:")){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}await adminUsers(env,db,chat,Number(data.split(":")[1])||0);await answerCb(env,q.id);return;}
  if(data==="adm_users_noop"){await answerCb(env,q.id);return;}
  if(data.startsWith("adm_user:")){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}await adminUserDetail(env,db,chat,data.slice(9));await answerCb(env,q.id);return;}
  if(data.startsWith("adm_user_toggle:")){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}const id=data.slice(16);if(db.users?.[id])db.users[id].banned=!db.users[id].banned;await saveDB(env,db);await adminUserDetail(env,db,chat,id);await answerCb(env,q.id,"وضعیت کاربر به‌روزرسانی شد.");return;}
  if(data==="adm_home"){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}await adminPanel(env,db,chat);await answerCb(env,q.id);return;}
  if(data==="adm_stats"){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}await saveDB(env,db);await adminStats(env,db,chat);await answerCb(env,q.id);return;}
  if(data==="adm_news_now"){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}await answerCb(env,q.id,"در حال بررسی و انتشار خبرها…");const result=await postGtaNews(env,db,true);await saveDB(env,db);await send(env,chat,"📰 "+esc(result));return;}
  if(data==="adm_lock"){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}delete db.admin;await saveDB(env,db);await answerCb(env,q.id,"پنل قفل شد.");return;}
  if(data.startsWith("adm_tog:")){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}const key=data.slice(8);db.settings[key]=!db.settings[key];await saveDB(env,db);await adminPanel(env,db,chat);await answerCb(env,q.id,"ذخیره شد.");return;}
  if(data.startsWith("adm_ask:")){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}db.adminInput??={};db.adminInput[String(user.id)]=data.slice(8);await saveDB(env,db);await send(env,chat,"مقدار جدید را ارسال کن.");await answerCb(env,q.id);return;}
  if(data==="adm_veh_menu"||data==="adm_cheat_menu"||data==="adm_tut_menu"){if(!isAdmin(env,user,db)){await answerCb(env,q.id,"دسترسی ندارید.",true);return;}await send(env,chat,"این بخش مدیریت در مرحله بعدی تکمیل می‌شود.");await answerCb(env,q.id);return;}
  await answerCb(env,q.id);
}
async function cheatsMenu(env:Env,db:AnyObj,chat:number){await send(env,chat,"🎮 <b>مرجع کد تقلب‌های GTA VI</b>\nپلتفرم را انتخاب کن:",inline([[{text:"🎮 کدهای PS5",callback_data:"cheats:PS5"},{text:"🟢 کدهای Xbox",callback_data:"cheats:Xbox"}]]));}
async function tutorialsMenu(env:Env,db:AnyObj,chat:number){
  const rows=db.tutorials.map((t:AnyObj)=>[{text:t.title,url:t.type==="link"?t.content:undefined,callback_data:t.type==="link"?undefined:"tut:"+t.id}]);
  await send(env,chat,"🎓 <b>آموزش‌های بازی</b>\nروی عنوان آموزش بزن:",inline(rows));
}

const NEWS_RSS_SOURCES = [
  {id:"ign",name:"IGN",url:"https://www.ign.com/rss/v2/articles/feed",official:false},
  {id:"gamespot",name:"GameSpot",url:"https://www.gamespot.com/feeds/news/",official:false},
  {id:"gamesradar",name:"GamesRadar+",url:"https://www.gamesradar.com/feeds.xml",official:false},
  {id:"eurogamer",name:"Eurogamer",url:"https://www.eurogamer.net/feed",official:false},
  {id:"pcgamer",name:"PC Gamer",url:"https://www.pcgamer.com/feeds.xml",official:false},
  {id:"vgc",name:"VGC",url:"https://www.videogameschronicle.com/feed/",official:false},
  {id:"rockstarintel",name:"RockstarINTEL",url:"https://rockstarintel.com/feed/",official:false},
  {id:"gtaboom",name:"GTA BOOM",url:"https://www.gtaboom.com/feed/",official:false},
  {id:"playstation",name:"PlayStation Blog",url:"https://blog.playstation.com/feed/",official:true},
  {id:"xbox",name:"Xbox Wire",url:"https://news.xbox.com/en-us/feed/",official:true},
  {id:"taketwo",name:"Take-Two Interactive",url:"https://ir.take2games.com/rss/news-releases.xml?items=15",official:true}
];
const NEWS_GTA_RE = /\b(?:gta\s*vi|gta\s*6|grand theft auto\s*(?:vi|6))\b/i;
const ROCKSTAR_LIST_QUERY = "query NewswireList($locale:String!,$page:Int!,$limit:Int){posts(page:$page,locale:$locale,limit:$limit){results{id:id_hash url title primary_tags{name} secondary_tags{name}}}}";
const ROCKSTAR_DETAIL_QUERY = "query NewswirePost($id_hash:String!,$locale:String!){post(id_hash:$id_hash,locale:$locale){subtitle}}";
function xmlText(value:string):string {
  return value.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g,"$1").replace(/<[^>]*>/g," ")
    .replace(/&amp;/g,"&").replace(/&lt;/g,"<").replace(/&gt;/g,">")
    .replace(/&quot;/g,'"').replace(/&apos;/g,"'").replace(/&#(\d+);/g,(_,n)=>String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-f]+);/gi,(_,n)=>String.fromCodePoint(parseInt(n,16))).replace(/\s+/g," ").trim();
}
function xmlField(block:string,...names:string[]):string {
  for(const name of names){
    const re=new RegExp("<"+name+"(?:\\s[^>]*)?>([\\s\\S]*?)</"+name+"\\s*>","i");
    const m=block.match(re);if(m)return xmlText(m[1]);
  }
  const link=block.match(/<link\b[^>]*href=["']([^"']+)["'][^>]*\/?>/i);
  return link?xmlText(link[1]):"";
}
function rawXmlField(block:string,...names:string[]):string {
  for(const name of names){const re=new RegExp("<"+name+"(?:\\s[^>]*)?>([\\s\\S]*?)</"+name+"\\s*>","i");const m=block.match(re);if(m)return m[1].replace(/^<!\[CDATA\[/,"").replace(/\]\]>$/,"").trim();}
  return "";
}
function htmlText(value:string):string {
  return xmlText(value.replace(/<(script|style|svg|noscript|nav|footer|header|form)\b[\s\S]*?<\/\1>/gi," ")
    .replace(/<\/(p|div|section|article|h[1-6]|li|br|blockquote)>/gi,"\n")
    .replace(/<br\s*\/?\s*>/gi,"\n"));
}
function metaValue(source:string,key:string):string {
  const tags=source.match(/<meta\b[^>]*>/gi)||[];
  for(const tag of tags){const prop=tag.match(/(?:property|name)=["']([^"']+)["']/i)?.[1];if(prop?.toLowerCase()!==key.toLowerCase())continue;return tag.match(/content=["']([^"']+)["']/i)?.[1]||"";}
  return "";
}
async function fetchFullArticle(url:string,fallbackImage=""):Promise<AnyObj> {
  const r=await fetch(url,{headers:{"User-Agent":"Mozilla/5.0 (compatible; EmiXVI-NewsBot/1.0)","Accept":"text/html,application/xhtml+xml"},redirect:"follow",signal:AbortSignal.timeout(25000)});
  if(!r.ok)throw new Error("Article page HTTP "+r.status);
  const html=await r.text();
  let section=html.match(/<article\b[^>]*>([\s\S]*?)<\/article>/i)?.[1]||html.match(/<main\b[^>]*>([\s\S]*?)<\/main>/i)?.[1]||"";
  if(!section){const body=html.match(/<body\b[^>]*>([\s\S]*?)<\/body>/i);section=body?.[1]||"";}
  let body=htmlText(section).replace(/\n[ \t]+/g,"\n").replace(/\n{3,}/g,"\n\n").trim();
  if(body.length<240){const jsonBody=html.match(/"articleBody"\s*:\s*"((?:\\.|[^"\\])*)"/i);if(jsonBody){try{body=htmlText(JSON.parse('"'+jsonBody[1]+'"'));}catch{}}}
  const image=metaValue(html,"og:image")||metaValue(html,"twitter:image")||metaValue(html,"twitter:image:src")||fallbackImage;
  let imageUrl="";try{imageUrl=image?new URL(image,url).toString():"";}catch{}
  const description=htmlText(metaValue(html,"og:description")||metaValue(html,"description")||"");
  if(body.length<240&&description.length>body.length)body=description;
  if(body.length<240)throw new Error("Full article text was not available; keeping this news pending for retry.");
  return {text:body.slice(0,24000),image_url:imageUrl,title:htmlText(metaValue(html,"og:title")||"")};
}
async function fetchRssNews(source:typeof NEWS_RSS_SOURCES[number]):Promise<AnyObj[]> {
  const r=await fetch(source.url,{headers:{"User-Agent":"Mozilla/5.0 EmiXVI-NewsBot/1.0 (+RSS reader)"},signal:AbortSignal.timeout(18000)});
  if(!r.ok)throw new Error(source.name+" RSS HTTP "+r.status);
  const xml=await r.text();
  const blocks=xml.match(/<(?:item|entry)\b[\s\S]*?<\/(?:item|entry)\s*>/gi)||[];
  const out:AnyObj[]=[];
  for(const block of blocks){
    const title=xmlField(block,"title");
    let link=xmlField(block,"link","guid");
    if(!link||!/^https?:\/\//i.test(link)){const m=block.match(/<link\b[^>]*href=["']([^"']+)["']/i);if(m)link=m[1];}
    const rawSummary=rawXmlField(block,"content:encoded","content","description","summary");
    const summary=htmlText(rawSummary).slice(0,9000);
    const imageMatch=(rawSummary+" "+block).match(/<(?:img|media:content|media:thumbnail|enclosure)\b[^>]*(?:src|url)=["']([^"']+)["']/i);
    if(title&&link&&NEWS_GTA_RE.test(title+" "+summary)){
      try{link=new URL(link,source.url).toString();}catch{}
      out.push({source_id:source.id,source_name:source.name,official:source.official,title,summary,url:link,image_url:imageMatch?.[1]||""});
    }
  }

  return out;
}
async function fetchRockstarNews():Promise<AnyObj[]> {
  const r=await fetch("https://graph.rockstargames.com/",{method:"POST",headers:{"Content-Type":"application/json","User-Agent":"Mozilla/5.0 EmiXVI-NewsBot/1.0"},body:JSON.stringify({query:ROCKSTAR_LIST_QUERY,variables:{locale:"en_us",page:1,limit:50}}),signal:AbortSignal.timeout(25000)});
  if(!r.ok)throw new Error("Rockstar Newswire HTTP "+r.status);
  const payload=await r.json() as AnyObj;
  if(!payload.data)throw new Error("Rockstar Newswire returned no data");
  const posts=payload.data.posts?.results||[];
  return posts.filter((p:AnyObj)=>NEWS_GTA_RE.test([p.title,...(p.primary_tags||[]).map((x:AnyObj)=>x.name),...(p.secondary_tags||[]).map((x:AnyObj)=>x.name)].join(" "))&&p.url&&p.id)
    .map((p:AnyObj)=>({source_id:"rockstar",source_name:"Rockstar Newswire",official:true,title:String(p.title||""),summary:"",url:new URL(p.url,"https://www.rockstargames.com").toString(),rockstar_id:String(p.id)}));
}
async function translateNews(env:Env,item:AnyObj,articleText:string):Promise<string> {
  if(!env.GEMINI_API_KEY)throw new Error("GEMINI_API_KEY در تنظیمات Cloudflare Worker ثبت نشده است.");
  const chunks:string[]=[];let rest=articleText.trim();
  while(rest.length>6200){let cut=rest.lastIndexOf("\n\n",6200);if(cut<3000)cut=rest.lastIndexOf(" ",6200);if(cut<3000)cut=6200;chunks.push(rest.slice(0,cut).trim());rest=rest.slice(cut).trim();}
  if(rest)chunks.push(rest);
  const translated:string[]=[];
  for(let i=0;i<chunks.length;i++){
    const prompt="متن کامل خبر زیر درباره GTA VI را به فارسی روان و دقیق ترجمه کن. خلاصه نکن و هیچ پاراگراف یا جزئیات خبری را حذف نکن. اطلاعات تازه اضافه نکن و ترتیب متن را حفظ کن. نام اشخاص، مکان‌ها و اصطلاحات بازی را درست نگه دار. ادعای تأییدنشده را قطعی جلوه نده. فقط ترجمه فارسی را برگردان. بخش "+(i+1)+" از "+chunks.length+".\n\nعنوان: "+item.title+"\nمنبع: "+item.source_name+"\n\n"+chunks[i];
    const endpoint="https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent";
    const delays=[0,2000,5000];let lastError:unknown=null;let result="";
    for(let attempt=0;attempt<delays.length;attempt++){
      if(delays[attempt])await new Promise(resolve=>setTimeout(resolve,delays[attempt]));
      try{
        const r=await fetch(endpoint,{method:"POST",headers:{"Content-Type":"application/json","x-goog-api-key":env.GEMINI_API_KEY},body:JSON.stringify({contents:[{parts:[{text:prompt}]}],generationConfig:{maxOutputTokens:8192,temperature:0.2}}),signal:AbortSignal.timeout(35000)});
        const data=await r.json() as AnyObj;
        if(!r.ok)throw new Error("Gemini: "+(data.error?.message||"HTTP "+r.status));
        result=data.candidates?.[0]?.content?.parts?.map((p:AnyObj)=>p.text||"").join("").trim()||"";
        if(!result)throw new Error("Gemini پاسخ متنی برنگرداند.");
        break;
      }catch(e){lastError=e;console.error("Gemini translation attempt "+(attempt+1)+" failed:",e);}
    }
    if(!result)throw lastError instanceof Error?lastError:new Error(String(lastError||"Gemini unavailable"));
    translated.push(result);
  }
  return translated.join("\n\n");
}
async function sendNewsPost(env:Env,channel:string,item:AnyObj,translated:string):Promise<void> {
  const image=String(item.image_url||"");
  const caption="📰 <b>"+esc(item.title||"اخبار GTA VI")+"</b>\n🗞 منبع: <b>"+esc(item.source_name)+"</b>";
  if(image)await tg(env,"sendPhoto",{chat_id:channel,photo:image,caption,parse_mode:"HTML"});
  else if(item.source_id==="rockstar")throw new Error("تصویر اصلی خبر Rockstar پیدا نشد؛ خبر برای تلاش بعدی نگه داشته شد.");
  else await send(env,channel,caption);
  const chunks:string[]=[];let remaining=translated.trim();
  while(remaining.length>3500){let cut=remaining.lastIndexOf("\n\n",3500);if(cut<1800)cut=remaining.lastIndexOf(" ",3500);if(cut<1800)cut=3500;chunks.push(remaining.slice(0,cut).trim());remaining=remaining.slice(cut).trim();}
  if(remaining)chunks.push(remaining);
  for(let i=0;i<chunks.length;i++)await send(env,channel,"<b>"+(i===0?"📖 متن کامل خبر":"📖 ادامه خبر")+" ("+(i+1)+"/"+chunks.length+")</b>\n\n"+esc(chunks[i]),undefined,{disable_web_page_preview:true});
  await send(env,channel,"🔗 <a href=\""+esc(item.url)+"\">مشاهده منبع اصلی</a>");
}

async function postGtaNews(env:Env,db:AnyObj,force=false):Promise<string> {
  const channel=String(db.settings.news_channel||"").trim();
  if(!channel)return "کانال اخبار تنظیم نشده است.";
  const collected:AnyObj[]=[];let sourceErrors=0;
  let rockstarOk=false;
  try{collected.push(...await fetchRockstarNews());rockstarOk=true;}catch(e){sourceErrors++;console.error("Rockstar news:",e);}
  const rss=await Promise.allSettled(NEWS_RSS_SOURCES.map(fetchRssNews));
  for(const item of rss){if(item.status==="fulfilled")collected.push(...item.value);else{sourceErrors++;console.error("RSS source:",item.reason);}}
  const posted:string[]=Array.isArray(db.posted_news_links)?db.posted_news_links:[];
  const seen=new Set(posted);
  const initialized:string[]=Array.isArray(db.news_initialized_sources)?db.news_initialized_sources:[];
  const grouped=new Map<string,AnyObj[]>();
  for(const item of collected){const a=grouped.get(item.source_id)||[];a.push(item);grouped.set(item.source_id,a);}
  const candidates:AnyObj[]=[];
  for(const [sourceId,items] of grouped){
    if(!force&&!initialized.includes(sourceId)){
      for(const item of items)if(!seen.has(item.url)){posted.push(item.url);seen.add(item.url);}
    }else for(const item of items)if(!seen.has(item.url))candidates.push(item);
  }
  const answered=NEWS_RSS_SOURCES.filter((_,i)=>rss[i].status==="fulfilled").map(s=>s.id);
  if(rockstarOk)answered.push("rockstar");
  if(!force)db.news_initialized_sources=[...new Set([...initialized,...answered])];
  if(!collected.length){await saveDB(env,db);return sourceErrors?"منابع خبری پاسخ ندادند؛ بعداً دوباره تلاش می‌کنم.":"فعلاً خبر تازه‌ای پیدا نشد.";}
  await saveDB(env,db);
  let sent=0;const failures:string[]=[];
  const failed:AnyObj=db.news_failures??={};
  // Few items per run (Worker time and request limits); items that failed 5 times are skipped.
  for(const item of candidates.filter(c=>(failed[c.url]||0)<5).slice(0,force?1:2)){
    try{
      const article=await fetchFullArticle(String(item.url),String(item.image_url||""));
      item.image_url=article.image_url||String(item.image_url||"");
      const translated=await translateNews(env,item,String(article.text||""));
      await sendNewsPost(env,channel,item,translated);
      posted.push(item.url);seen.add(item.url);sent++;await saveDB(env,db);
    }catch(e){failed[item.url]=(failed[item.url]||0)+1;failures.push(String(e));console.error("News post failed:",e);continue;}
  }
  db.posted_news_links=posted.slice(-1000);await saveDB(env,db);
  if(failures.length)return "ترجمه/ارسال خبر ناموفق بود: "+failures[0];
  return "✅ "+sent+" خبر فارسی منتشر شد."+(sourceErrors?" ("+sourceErrors+" منبع پاسخ نداد)":"");
}

async function telegramUpdate(env:Env,db:AnyObj,update:AnyObj) {
  if(update.message) await handleMessage(env,db,update.message);
  else if(update.callback_query) await handleCallback(env,db,update.callback_query);
}
export default {
  async fetch(request:Request,env:Env,ctx:ExecutionContext):Promise<Response> {
    const url=new URL(request.url);
    if(request.method==="GET" && url.pathname==="/") return new Response("EmiX.VI Cloudflare Worker is running",{status:200});
    if(request.method!=="POST" || url.pathname!=="/telegram/webhook") return new Response("Not found",{status:404});
    if(request.headers.get("X-Telegram-Bot-Api-Secret-Token")!==env.TELEGRAM_WEBHOOK_SECRET) return new Response("Unauthorized",{status:401});
    let update:AnyObj;try{update=await request.json() as AnyObj;}catch{return new Response("Bad JSON",{status:400});}
    ctx.waitUntil((async()=>{const db=await loadDB(env);try{await telegramUpdate(env,db,update);}finally{await saveDB(env,db);}})().catch(e=>console.error("update failed",e)));
    return new Response("OK",{status:200});
  },
  async scheduled(_controller:ScheduledController,env:Env,ctx:ExecutionContext) {
    ctx.waitUntil((async()=>{const db=await loadDB(env);if(!db.settings.auto_news)return;const result=await postGtaNews(env,db,false);console.log("Scheduled GTA VI news:",result);})().catch(e=>console.error("Scheduled news failed:",e)));
  }
};
