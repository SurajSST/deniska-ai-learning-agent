(()=>{'use strict';
const translations={
'Learning Hub':'अध्ययन केन्द्र','Learning hub':'अध्ययन केन्द्र','All subjects':'सबै विषयहरू','Open lessons':'पाठ खोल्नुहोस्','Choose a subject':'विषय छान्नुहोस्','Personal Study Space':'व्यक्तिगत अध्ययन कक्ष','My Study Space':'मेरो अध्ययन कक्ष','Study smarter':'स्मार्ट तरिकाले पढ्नुहोस्','Understand deeply':'गहिरो बुझ्नुहोस्','Practise often':'नियमित अभ्यास गर्नुहोस्','Grade 11':'कक्षा ११','Grade 12':'कक्षा १२','Mathematics':'गणित','Biology':'जीवविज्ञान','Zoology':'प्राणीशास्त्र','Chemistry':'रसायनशास्त्र','Physics':'भौतिकशास्त्र','Computer Science':'कम्प्युटर विज्ञान','Compulsory English':'अनिवार्य अङ्ग्रेजी','Compulsory Nepali':'अनिवार्य नेपाली','English':'अङ्ग्रेजी','Nepali':'नेपाली','About':'परिचय','Journey':'यात्रा','Learning':'अध्ययन','AI Project':'एआई परियोजना','Creative':'सिर्जनात्मकता','Connect':'सम्पर्क','Open lessons →':'पाठ खोल्नुहोस् →','Open lessons':'पाठ खोल्नुहोस्','← Learning hub':'← अध्ययन केन्द्र','← Learning Hub':'← अध्ययन केन्द्र','← All subjects':'← सबै विषयहरू','Your goals.':'तपाईंका लक्ष्यहरू।','Your study journey.':'तपाईंको अध्ययन यात्रा।','Create or open a profile':'प्रोफाइल बनाउनुहोस् वा खोल्नुहोस्','Saved profiles on this device':'यस उपकरणमा सुरक्षित प्रोफाइलहरू','Display name / nickname':'देखिने नाम / उपनाम','Current level':'हालको तह','Main target':'मुख्य लक्ष्य','Target date (optional)':'लक्ष्य मिति (ऐच्छिक)','Topics I find difficult (optional)':'मलाई कठिन लाग्ने विषयहरू (ऐच्छिक)','Save profile & build plan':'प्रोफाइल सुरक्षित गरी योजना बनाउनुहोस्','New profile':'नयाँ प्रोफाइल','Delete profile':'प्रोफाइल हटाउनुहोस्','Choose your subjects':'आफ्ना विषयहरू छान्नुहोस्','Preferred learning style':'मनपर्ने सिकाइ शैली','Current confidence':'आफ्नो आत्मविश्वासको स्तर','Generate my study plan':'मेरो अध्ययन योजना बनाउनुहोस्','Your progress overview':'तपाईंको प्रगति विवरण','Your study timetable':'तपाईंको अध्ययन समयतालिका','Weekly reflection':'साप्ताहिक समीक्षा','Save reflection':'समीक्षा सुरक्षित गर्नुहोस्','Specialist study agents':'विशेषज्ञ अध्ययन सहायकहरू','Privacy & safety':'गोपनीयता र सुरक्षा','Free access':'निःशुल्क पहुँच','Study support':'अध्ययन सहयोग','Sample micro-lesson':'नमुना सूक्ष्म-पाठ','Self-check':'आफैँ जाँच्नुहोस्','Correct':'सही','Not quite':'ठीक भएन','Reading comprehension':'पठनबोध','Writing':'लेखन','Grammar':'व्याकरण','Vocabulary':'शब्दभण्डार','Practice':'अभ्यास','Open':'खोल्नुहोस्','Save':'सुरक्षित गर्नुहोस्','Back':'पछाडि','Next':'अर्को','Search':'खोज्नुहोस्','Submit':'पेश गर्नुहोस्','Start':'सुरु गर्नुहोस्','Continue':'जारी राख्नुहोस्','Home':'गृहपृष्ठ'
};
const reverse=Object.fromEntries(Object.entries(translations).map(([a,b])=>[b,a]));
const key='deniska_language_v1';
function apply(lang){document.documentElement.lang=lang==='ne'?'ne':'en';document.documentElement.dataset.language=lang;
const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=walker.nextNode()){if(!n.nodeValue.trim()||n.parentElement.closest('script,style,button[data-lang-control],.deniska-language-menu'))continue;let value=n.nodeValue;const dict=lang==='ne'?translations:reverse;for(const [from,to] of Object.entries(dict).sort((a,b)=>b[0].length-a[0].length)){const esc=from.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');const pre=/^[A-Za-z0-9]/.test(from)?'\\b':'';const suf=/[A-Za-z0-9]$/.test(from)?'\\b':'';value=value.replace(new RegExp(pre+esc+suf,'g'),()=>to)}n.nodeValue=value}
document.querySelectorAll('[data-i18n]').forEach(el=>{const k=el.dataset.i18n;if(lang==='ne'&&translations[k])el.textContent=translations[k];else if(lang==='en'&&reverse[k])el.textContent=reverse[k]});
try{localStorage.setItem(key,lang)}catch{}
}
function mount(){const nav=document.querySelector('header nav, header .nav, header .wrap.nav');if(!nav||document.querySelector('[data-lang-control]'))return;
const wrap=document.createElement('div');wrap.dataset.langControl='';wrap.style.cssText='position:relative;display:flex;align-items:center;gap:6px;margin-left:12px;flex-shrink:0';
const button=document.createElement('button');button.type='button';button.setAttribute('aria-label','Choose language / भाषा छान्नुहोस्');button.title='Choose language / भाषा छान्नुहोस्';button.textContent='🌐 भाषा';button.style.cssText='border:1px solid #8df0cf88;border-radius:12px;padding:8px 11px;background:#10253a;color:#f4f7ff;font-family:inherit;font-size:13px;font-weight:700;cursor:pointer;white-space:nowrap';
const menu=document.createElement('div');menu.className='deniska-language-menu';menu.hidden=true;menu.style.cssText='position:absolute;right:0;top:calc(100% + 8px);z-index:1000;min-width:150px;padding:7px;background:#102238;border:1px solid #8df0cf66;border-radius:12px;box-shadow:0 12px 35px #0009';
[['en','🇬🇧 English'],['ne','🇳🇵 नेपाली']].forEach(([lang,label])=>{const choice=document.createElement('button');choice.type='button';choice.textContent=label;choice.style.cssText='display:block;width:100%;text-align:left;border:0;border-radius:8px;padding:10px;background:transparent;color:#f4f7ff;font-family:inherit;font-size:14px;font-weight:600;cursor:pointer';choice.addEventListener('click',()=>{apply(lang);menu.hidden=true;button.textContent=lang==='ne'?'🌐 नेपाली':'🌐 English'});menu.append(choice)});
button.addEventListener('click',()=>{menu.hidden=!menu.hidden});document.addEventListener('click',e=>{if(!wrap.contains(e.target))menu.hidden=true});
wrap.append(button,menu);nav.append(wrap);
let lang='en';try{lang=localStorage.getItem(key)||'en'}catch{}apply(lang);button.textContent=lang==='ne'?'🌐 नेपाली':'🌐 English';
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
// Load the shared PWA updater on curriculum pages that use this language helper.
(function () {
  if (document.querySelector('script[src$="pwa.js"]')) return;
  const current = document.currentScript;
  if (!current) return;
  const updater = document.createElement("script");
  updater.src = new URL("pwa.js", current.src).href;
  updater.defer = true;
  document.head.appendChild(updater);
})();
