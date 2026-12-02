// Offline card behavior; no browser, network or HA required.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
let Card;
const context = { HTMLElement: class {}, customElements: {
  get: () => undefined, define: (_, cls) => { Card = cls; }
}, window: {}, URL };
vm.createContext(context);
vm.runInContext(fs.readFileSync("custom_components/anime_benchmark/static/anime-benchmark-card.impl.js","utf8"), context);
const card = new Card();
assert.match(card.catalogBadge({tracked:false,review_required:true}), /REVIEW/);
assert.match(card.catalogBadge({tracked:true,match_type:"exact"}), /TRACKED/);
assert.match(card.catalogBadge({tracked:false,match_type:"none"}), /NEW/);
assert.equal(card.effectiveCatalog(null).review_required, true);
assert.equal(card.candidatePreview({rating:null,score_status:"identity_review"}).score, null);
assert.equal(card.candidatePreview({rating:71.2,score_status:"tracked_v2"}).type,"V2");
assert.equal(card.candidatePreview({rating:64,score_status:"provisional"}).type,"odhad");
card._output = {innerHTML:"",querySelector:()=>null};
const payload = {title:"Suicide Squad ISEKAI",anilist_id:123,queue_configured:true,
  catalog:{tracked:false,match_type:"none"},score_status:"provisional"};
card._renderResult({state:"64"},payload);
assert.match(card._output.innerHTML,/Later/);
card._renderResult({state:"unknown"},{...payload,catalog:{tracked:false,review_required:true},score_status:"identity_review"});
assert.doesNotMatch(card._output.innerHTML,/later-action/);
assert.match(card._output.innerHTML,/REVIEW/);
card._renderResult({state:"71.2"},{...payload,catalog:{tracked:true},score_status:"tracked_v2"});
assert.doesNotMatch(card._output.innerHTML,/later-action/);
console.log("PASS frontend identity decisions and Later visibility");
