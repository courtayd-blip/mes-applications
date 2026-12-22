/* 10 mini-jeux autonomes : progression locale, sans ressource externe */
(()=>{
const root=document.getElementById('play');if(!root)return;
const $g=id=>root.querySelector('#'+id);
const titles={memory:'Memory des animaux',shapes:'Tri des formes',shadows:'Ombres mystérieuses',count:'Compte les objets',puzzle:'Puzzle magique',sound:'Devine l’animal au bruit',colors:'Chasse aux couleurs',logic:'Suite logique',diff:'Les différences',maze:'Petit labyrinthe',jigsaw:'Mes puzzles',letters:'La chasse aux lettres',bunny:'Nourris le lapin',bigger:'Plus grand ou plus petit',intruder:'Le jeu des intrus',fishing:'La pêche aux poissons',balloons:'Éclate les ballons',bubbles:'Bulles magiques',frogjump:'Le saut de la grenouille',carrace:'Course de voitures',music:'Mon petit orchestre'};
const animals=[['🦁','lion'],['🐘','éléphant'],['🐵','singe'],['🐸','grenouille'],['🐰','lapin'],['🐼','panda'],['🦊','renard'],['🐧','pingouin']];
const shapes=[['🔺','triangle'],['🟦','carré'],['⚪','rond'],['⭐','étoile']];
const colors=[['🔴','rouge'],['🔵','bleu'],['🟡','jaune'],['🟢','vert'],['🟣','violet'],['🟠','orange']];
const logicSets=[['🍎','🍌','🍎','🍌','🍎','🍌'],['⭐','🌙','⭐','🌙','⭐','🌙'],['🐶','🐱','🐶','🐱','🐶','🐱'],['🔴','🔵','🟢','🔴','🔵','🟢']];
let game='',round=0,score=0,locked=false,answer=null,deck=[],flipped=[],matched=0,mazeStep=0;
let stars=0;try{stars=Number(localStorage.getItem('mpmGamesStars')||0)||0}catch(e){}
function showStars(){$g('gameProgress').textContent='⭐ '+stars+' étoile'+(stars>1?'s':'')+' gagnée'+(stars>1?'s':'');$g('gameStars').textContent='⭐ '+stars}
function shuffle(a){return [...a].sort(()=>Math.random()-.5)}
function pick(a){return a[Math.floor(Math.random()*a.length)]}
function options(correct,all,format=x=>x){let rest=shuffle(all.filter(x=>x!==correct)).slice(0,3);return shuffle([correct,...rest]).map(x=>({value:x,label:format(x)}))}
function start(id){game=id;round=0;score=0;locked=false;matched=0;mazeStep=0;if(window.mpmArcadeCleanup)window.mpmArcadeCleanup();$g('gameChoices').style.display='grid';$g('gameHome').style.display='none';$g('gameStage').style.display='block';$g('gameTitle').textContent=titles[id];showStars();if(id==='memory')memory();else if(id==='jigsaw')jigsaw();else if(['balloons','bubbles','frogjump','carrace'].includes(id))arcade(id);else if(id==='music')music();else next()}
function finish(ok,msg){if(ok){locked=true;score++;stars++;try{localStorage.setItem('mpmGamesStars',String(stars))}catch(e){}showStars();$g('gameFeedback').textContent='🎉 Bravo ! '+(msg||'Tu as trouvé !');$g('gameChoices').querySelectorAll('button').forEach(b=>b.disabled=true);$g('gameNext').style.display='inline-block';$g('gameNext').textContent=round>=4?'Terminer 🎉':'Défi suivant ➜'}else{locked=false;$g('gameFeedback').textContent='😊 Pas encore ! Regarde bien et essaie encore.'}}
let jigsawSize=2,jigsawPlaced=[],jigsawSelected=null,jigsawImage='',jigsawTheme='dog';
const jigsawThemes=[
 {id:'dog',name:'Petit chien bleu',emoji:'🐶'},
 {id:'hero',name:'Héros araignée',emoji:'🕷️'},
 {id:'car',name:'Bolide rouge',emoji:'🏎️'}
];
function jigsawArtwork(){
 let art='';
 if(jigsawTheme==='dog')art='<rect width="400" height="400" fill="#b9eaff"/><circle cx="320" cy="72" r="42" fill="#ffe17b"/><path d="M0 280Q100 220 200 275T400 265V400H0Z" fill="#78d58e"/><ellipse cx="200" cy="250" rx="100" ry="112" fill="#398fd0"/><path d="M128 190Q65 70 115 105Q165 125 165 195Z" fill="#286da9"/><path d="M235 190Q250 70 290 112Q310 145 265 205Z" fill="#286da9"/><ellipse cx="200" cy="270" rx="61" ry="54" fill="#d9f3ff"/><circle cx="170" cy="230" r="10" fill="#183c58"/><circle cx="230" cy="230" r="10" fill="#183c58"/><ellipse cx="200" cy="258" rx="13" ry="9" fill="#183c58"/><path d="M180 280Q200 300 220 280" fill="none" stroke="#183c58" stroke-width="7" stroke-linecap="round"/><circle cx="145" cy="265" r="12" fill="#ff9eaa"/><circle cx="255" cy="265" r="12" fill="#ff9eaa"/><path d="M105 355Q200 330 295 355" stroke="#fff" stroke-width="8" fill="none" stroke-linecap="round"/>';
 else if(jigsawTheme==='hero')art='<rect width="400" height="400" fill="#9bdcff"/><path d="M0 0H400V400H0Z" fill="#78c9ee"/><path d="M0 300L90 220L150 300L235 180L310 285L400 210V400H0Z" fill="#5574a8"/><circle cx="200" cy="110" r="53" fill="#ff4f59"/><path d="M155 95Q200 55 245 95L232 135H168Z" fill="#e52e46"/><path d="M166 104L194 112L178 126Z M234 104L206 112L222 126Z" fill="#fff"/><path d="M200 160L135 210L150 330L200 365L250 330L265 210Z" fill="#286dc4" stroke="#164b91" stroke-width="8"/><path d="M150 210L92 275L115 300L175 245M250 210L308 275L285 300L225 245" fill="#ff4f59" stroke="#c92e49" stroke-width="8" stroke-linejoin="round"/><path d="M200 168L200 350M145 245L255 245M160 300L240 300" stroke="#fff" stroke-width="4" opacity=".8"/><path d="M200 178L175 200L200 222L225 200Z" fill="none" stroke="#fff" stroke-width="4"/><circle cx="65" cy="65" r="9" fill="#fff"/><circle cx="335" cy="90" r="7" fill="#fff"/>';
 else art='<rect width="400" height="400" fill="#aee7ff"/><circle cx="320" cy="70" r="40" fill="#ffe37b"/><path d="M0 275H400V400H0Z" fill="#8bd58b"/><path d="M0 325L400 285" stroke="#fff" stroke-width="8" stroke-dasharray="28 22"/><path d="M65 260Q80 205 145 205H260Q300 205 325 255L350 290H48Z" fill="#ef3d43" stroke="#a51f31" stroke-width="9" stroke-linejoin="round"/><path d="M125 210L155 160H245L285 210Z" fill="#ff7774" stroke="#a51f31" stroke-width="8" stroke-linejoin="round"/><path d="M165 170H235L260 208H140Z" fill="#bdeeff"/><circle cx="115" cy="292" r="34" fill="#26394c"/><circle cx="115" cy="292" r="15" fill="#dce8ee"/><circle cx="285" cy="292" r="34" fill="#26394c"/><circle cx="285" cy="292" r="15" fill="#dce8ee"/><rect x="178" y="225" width="48" height="43" rx="9" fill="#fff"/><text x="202" y="257" text-anchor="middle" font-size="32" font-weight="bold" fill="#e93640">7</text><path d="M55 260H350" stroke="#ffcf4d" stroke-width="9"/>';
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">'+art+'</svg>';
}
function jigsaw(){
 jigsawSize=level==='facile'?2:level==='difficile'?4:3;
 const n=jigsawSize,total=n*n;
 jigsawPlaced=Array(total).fill(false);jigsawSelected=null;
 const svg=jigsawArtwork();
 const artwork=svg.slice(svg.indexOf('>')+1,svg.lastIndexOf('</svg>'));
 $g('gameRound').textContent=n+' × '+n+' pièces';
 $g('gameFeedback').textContent='';
 $g('gameNext').style.display='none';
 $g('gameChoices').style.display='none';
 let slots='',pieces='';
 const order=shuffle(Array.from({length:total},(_,i)=>i));
 for(let i=0;i<total;i++){slots+='<button type="button" class="jigsaw-slot" data-slot="'+i+'" aria-label="Emplacement '+(i+1)+'">＋</button>'}
 for(const piece of order){const row=Math.floor(piece/n),col=piece%n,x=col*400/n,y=row*400/n,w=400/n;pieces+='<button type="button" class="jigsaw-piece" data-piece="'+piece+'" aria-label="Pièce '+(piece+1)+'"><svg xmlns="http://www.w3.org/2000/svg" viewBox="'+x+' '+y+' '+w+' '+w+'" preserveAspectRatio="xMidYMid slice">'+artwork+'</svg></button>'}
 $g('gameQuestion').innerHTML='<div class="jigsaw-instructions">🧩 Reconstitue l’image !<br><b>1. Choisis un univers, puis touche une pièce et sa place.</b></div><div class="jigsaw-themes">'+jigsawThemes.map(t=>'<button type="button" class="jigsaw-theme '+(t.id===jigsawTheme?'active':'')+'" data-theme="'+t.id+'">'+t.emoji+'<small>'+t.name+'</small></button>').join('')+'</div><div class="jigsaw-board" style="--jigsaw-n:'+n+'">'+slots+'</div><div class="jigsaw-tray" style="--jigsaw-n:'+n+'">'+pieces+'</div>';
 const board=$g('gameQuestion');
 board.querySelectorAll('[data-theme]').forEach(btn=>btn.addEventListener('click',()=>{jigsawTheme=btn.dataset.theme;locked=false;jigsaw()}));
 board.querySelectorAll('[data-piece]').forEach(btn=>btn.addEventListener('click',()=>{if(locked||btn.disabled)return;board.querySelectorAll('.jigsaw-piece').forEach(x=>x.classList.remove('selected'));btn.classList.add('selected');jigsawSelected=Number(btn.dataset.piece);$g('gameFeedback').textContent='Maintenant, touche la case où va cette pièce.'}));
 board.querySelectorAll('[data-slot]').forEach(slot=>slot.addEventListener('click',()=>{if(locked||jigsawSelected===null||slot.dataset.filled==='1')return;const target=Number(slot.dataset.slot);if(target!==jigsawSelected){$g('gameFeedback').textContent='😊 Essaie une autre case. Regarde la forme et les couleurs !';return}
 const piece=board.querySelector('[data-piece="'+jigsawSelected+'"]');slot.innerHTML=piece.innerHTML;slot.classList.add('filled');slot.dataset.filled='1';piece.disabled=true;piece.classList.remove('selected');piece.classList.add('used');jigsawPlaced[target]=true;jigsawSelected=null;
 if(jigsawPlaced.every(Boolean)){locked=true;stars++;try{localStorage.setItem('mpmGamesStars',String(stars))}catch(e){}showStars();$g('gameFeedback').textContent='🎉 Bravo ! Tu as reconstitué toute l’image !';$g('gameNext').style.display='inline-block';$g('gameNext').textContent='Faire un autre puzzle ➜'}
 else{$g('gameFeedback').textContent='⭐ Bravo ! Cette pièce est à sa place.'}
 }));
}
function music(){
 if(window.mpmArcadeCleanup)window.mpmArcadeCleanup();
 const q=$g('gameQuestion'),c=$g('gameChoices');
 c.style.display='none';$g('gameNext').style.display='none';$g('gameFeedback').textContent='';
 let audio=null,step=0,playing=false,cancelled=false,playbackToken=0;
 const notes=[['Do',261.63],['Ré',293.66],['Mi',329.63],['Fa',349.23],['Sol',392],['La',440],['Si',493.88],['Do aigu',523.25]];
 const melody=[0,2,4,2,0];
 const ensureAudio=async()=>{
  const Audio=window.AudioContext||window.webkitAudioContext;
  if(!Audio)throw new Error('Audio indisponible');
  if(!audio)audio=new Audio();
  if(audio.state==='suspended')await audio.resume();
  if(audio.state!=='running')throw new Error('Son indisponible');
  return audio;
 };
 const sound=async(freq,duration=.24,type='sine')=>{
  try{
   const ctx=await ensureAudio();
   if(cancelled)return;
   const o=ctx.createOscillator(),g=ctx.createGain();
   o.type=type;o.frequency.value=freq;
   g.gain.setValueAtTime(.0001,ctx.currentTime);
   g.gain.exponentialRampToValueAtTime(.18,ctx.currentTime+.02);
   g.gain.exponentialRampToValueAtTime(.0001,ctx.currentTime+duration);
   o.connect(g);g.connect(ctx.destination);o.start();o.stop(ctx.currentTime+duration+.03);
  }catch(e){$g('gameFeedback').textContent='Le son n’est pas disponible sur cet appareil.'}
 };
 const cleanup=()=>{
  cancelled=true;playbackToken++;playing=false;
  if(audio&&audio.state!=='closed')audio.close().catch(()=>{});
  audio=null;
  if(window.mpmArcadeCleanup===cleanup)window.mpmArcadeCleanup=null;
 };
 window.mpmArcadeCleanup=cleanup;
 const playMelody=async()=>{
  if(playing)return;
  const token=++playbackToken;playing=true;
  $g('gameFeedback').textContent='🎵 Écoute bien la mélodie…';
  try{
   await ensureAudio();
   for(const n of melody){
    if(cancelled||token!==playbackToken)return;
    await sound(notes[n][1],.32);
    await new Promise(resolve=>setTimeout(resolve,430));
   }
   if(!cancelled&&token===playbackToken)$g('gameFeedback').textContent='À toi ! Reproduis la mélodie en touchant les notes.';
  }catch(e){$g('gameFeedback').textContent='Appuie sur une touche pour activer le son.'}
  finally{if(token===playbackToken)playing=false}
 };
 $g('gameRound').textContent='Un petit orchestre rien que pour toi !';
 q.innerHTML='<div class="music-box"><p class="music-intro">🎹 Touche les touches pour jouer du piano !</p><div class="music-keys">'+notes.map((n,i)=>'<button type="button" class="music-key" data-note="'+i+'"><b>🎵</b><small>'+n[0]+'</small></button>').join('')+'</div><h4>🥁 La batterie rigolote</h4><div class="music-drums"><button type="button" data-drum="110">🥁<small>Tambour</small></button><button type="button" data-drum="180">🪘<small>Gros tambour</small></button><button type="button" data-drum="620">🔔<small>Cloche</small></button><button type="button" data-drum="900">✨<small>Cymbale</small></button></div><h4>🎶 Le défi musical</h4><p>Écoute la petite mélodie, puis essaie de la refaire !</p><button type="button" class="action" id="musicListen">▶️ Écouter la mélodie</button><button type="button" class="action" id="musicAgain">🔁 Recommencer le défi</button><div class="music-progress" id="musicProgress">Notes trouvées : 0 / 5</div></div>';
 q.querySelectorAll('[data-note]').forEach(b=>b.addEventListener('click',async()=>{
  const n=Number(b.dataset.note);await sound(notes[n][1]);
  if(step<melody.length){
   if(n===melody[step]){step++;$g('musicProgress').textContent='Notes trouvées : '+step+' / 5';if(step===5){$g('gameFeedback').textContent='🎉 Bravo ! Tu as refait la mélodie !';stars++;try{localStorage.setItem('mpmGamesStars',String(stars))}catch(e){}showStars();$g('gameNext').style.display='inline-block';$g('gameNext').textContent='Rejouer la mélodie 🎵'}}
   else{$g('gameFeedback').textContent='😊 Essaie encore la bonne note !'}
  }
 }));
 q.querySelectorAll('[data-drum]').forEach(b=>b.addEventListener('click',()=>{const f=Number(b.dataset.drum);sound(f,.18,f<200?'triangle':'sine')}));
 q.querySelector('#musicListen').addEventListener('click',playMelody);
 q.querySelector('#musicAgain').addEventListener('click',()=>{playbackToken++;playing=false;step=0;$g('musicProgress').textContent='Notes trouvées : 0 / 5';playMelody()});
}
function arcade(id){
 let hits=0,steps=0,timer=null,ended=false;
 const q=$g('gameQuestion'),c=$g('gameChoices');
 c.style.display='none';$g('gameNext').style.display='none';$g('gameFeedback').textContent='';
 const stop=()=>{ended=true;if(timer)clearInterval(timer);window.mpmArcadeCleanup=null};
 window.mpmArcadeCleanup=stop;
 const finishArcade=msg=>{if(ended)return;stop();stars++;try{localStorage.setItem('mpmGamesStars',String(stars))}catch(e){}showStars();$g('gameFeedback').textContent='🎉 '+msg+' ⭐';$g('gameNext').style.display='inline-block';$g('gameNext').textContent='Rejouer !'};
 const progress=(label)=>{$g('gameRound').textContent=label};
 if(id==='balloons'){
  progress('Éclate 12 ballons !');q.innerHTML='<div class="arcade-intro">🎈 Touche les ballons pour les faire éclater !</div><div class="arcade-field" id="arcadeField"></div>';
  const field=q.querySelector('#arcadeField');const emojis=['🎈','🎈','🎈','🎈','🎈','🎈','🎈','🎈','🎈','🎈','🎈','🎈'];
  field.innerHTML=emojis.map((e,i)=>'<button type="button" class="arcade-target balloon" data-hit="'+i+'" style="left:'+((i%4)*24+3)+'%;top:'+(Math.floor(i/4)*30+3)+'%">'+e+'</button>').join('');
  field.querySelectorAll('[data-hit]').forEach(b=>b.addEventListener('click',()=>{if(ended||b.disabled)return;b.disabled=true;b.textContent='✨';hits++;progress('Ballons éclatés : '+hits+' / 12');if(hits===12)finishArcade('Super ! Tous les ballons ont éclaté !')}));
 }else if(id==='bubbles'){
  progress('Éclate 15 bulles !');q.innerHTML='<div class="arcade-intro">🫧 Touche les bulles qui flottent !</div><div class="bubble-field" id="arcadeField"></div>';
  const field=q.querySelector('#arcadeField');
  for(let i=0;i<15;i++){const b=document.createElement('button');b.type='button';b.className='arcade-target bubble';b.textContent='🫧';b.style.left=(4+Math.random()*82)+'%';b.style.top=(8+Math.random()*75)+'%';b.style.animationDelay=(-Math.random()*3)+'s';b.addEventListener('click',()=>{if(ended||b.disabled)return;b.disabled=true;b.textContent='✨';hits++;progress('Bulles éclatées : '+hits+' / 15');if(hits===15)finishArcade('Quelle belle pluie de bulles !')});field.appendChild(b)}
 }else if(id==='frogjump'){
  const pads=['🪷','🪷','🪷','🪷','🏝️'];progress('5 sauts pour traverser !');q.innerHTML='<div class="arcade-intro">🐸 Aide la grenouille à traverser la mare !</div><div class="frog-track" id="frogTrack"><span class="frog">🐸</span>'+pads.map((p,i)=>'<button class="frog-pad" data-pad="'+i+'">'+p+'</button>').join('')+'</div><p class="arcade-help">Touche le nénuphar suivant.</p>';
  const track=q.querySelector('#frogTrack'),frog=track.querySelector('.frog');
  track.querySelectorAll('[data-pad]').forEach((b,i)=>b.addEventListener('click',()=>{if(ended||b.disabled)return;if(i!==steps){$g('gameFeedback').textContent='😊 Essaie le nénuphar juste après la grenouille !';return}b.disabled=true;b.textContent='🐸';steps++;frog.textContent='';progress('Sauts : '+steps+' / 5');if(steps===5)finishArcade('La grenouille est arrivée sur la berge !');else $g('gameFeedback').textContent='Hop ! Encore un saut !'}));
 }else if(id==='carrace'){
  progress('Évite 5 obstacles !');q.innerHTML='<div class="arcade-intro">🏎️ Choisis la voie libre pour éviter les obstacles !</div><div class="race-road" id="raceRoad"></div>';
  const road=q.querySelector('#raceRoad');
  const draw=()=>{if(ended)return;const safe=Math.floor(Math.random()*3);const obs=Array.from({length:3},(_,i)=>i===safe?'🟢':'🪨');road.innerHTML='<div class="race-obstacles">'+obs.map(x=>'<span>'+x+'</span>').join('')+'</div><div class="race-lanes">'+[0,1,2].map(i=>'<button class="race-lane" data-lane="'+i+'">'+(i===safe?'🏎️':'🛣️')+'</button>').join('')+'</div><p>Choisis une voie !</p>';road.querySelectorAll('[data-lane]').forEach(b=>b.addEventListener('click',()=>{if(ended)return;if(Number(b.dataset.lane)===safe){steps++;progress('Obstacles évités : '+steps+' / 5');$g('gameFeedback').textContent='💨 Bien piloté !';if(steps===5)finishArcade('Tu as gagné la course !');else draw()}else{$g('gameFeedback').textContent='Oups ! Essaie une autre voie au prochain virage.';draw()}}))};draw();
 }
}
function next(){locked=false;$g('gameNext').style.display='none';$g('gameFeedback').textContent='';$g('gameRound').textContent='Défi '+(round+1)+' sur 5';let q='',choices=[];
if(game==='shapes'){let a=pick(shapes);answer=a[1];q='<span>👀 Regarde la forme. Touche la même !</span><span class="game-big">'+a[0]+'</span>';choices=options(a,shapes,x=>x[0]+'<small>'+x[1]+'</small>')}
if(game==='letters'){const letters=['A','B','C','D','E','F','M','O','S','T'];answer=pick(letters);q='<span>🔤 Retrouve cette lettre !</span><span class="game-big">'+answer+'</span><span>Touche la même lettre en bas.</span>';choices=options(answer,letters,x=>x)}
if(game==='bunny'){const foods=[['🥕','carotte'],['🥬','salade'],['🍎','pomme'],['🍌','banane'],['🍓','fraise'],['🌽','maïs']];const food=pick(foods);answer=food[1];q='<span>🐰 Le lapin a faim !</span><span class="game-big">'+food[0]+'</span><span>Choisis le nom de ce qu’il veut manger.</span>';choices=options(answer,foods.map(x=>x[1]),x=>x)}
if(game==='bigger'){let a=1+Math.floor(Math.random()*9),b=1+Math.floor(Math.random()*9);while(a===b)b=1+Math.floor(Math.random()*9);answer=String(Math.max(a,b));q='<span>🔢 Quel nombre est le plus grand ?</span><span class="game-big">'+a+'  ou  '+b+'</span><span>Touche le plus grand nombre.</span>';choices=options(answer,Array.from({length:10},(_,i)=>String(i+1)),x=>x)}
if(game==='intruder'){const sets=[{items:['🐮','🐷','🐔','🚗'],odd:'🚗',name:'animaux de la ferme'},{items:['🍎','🍐','🍌','⚽'],odd:'⚽',name:'fruits'},{items:['🚗','🚌','🚲','🐠'],odd:'🐠',name:'moyens de transport'},{items:['🌞','⭐','🌙','🥕'],odd:'🥕',name:'éléments du ciel'}];const set=pick(sets);answer=set.odd;q='<span>🕵️ Trouve l’intrus !</span><span class="game-big">'+set.items.join(' ')+'</span><span>Quel élément ne fait pas partie des '+set.name+' ?</span>';choices=options(answer,set.items,x=>x)}
if(game==='fishing'){const fish=[['🐠','poisson tropical'],['🐟','poisson bleu'],['🐡','poisson rond'],['🦀','crabe']];const target=pick(fish);answer=target[0];q='<span>🎣 À la pêche !</span><span>Attrape le '+target[1]+' :</span><span class="game-big">'+target[0]+'</span><span>Touche le bon animal marin.</span>';choices=options(answer,fish.map(x=>x[0]),x=>x)}

if(game==='shadows'){let a=pick(animals);answer=a[0];q='<span>🐾 Quel animal vois-tu dans l’ombre ?</span><span class="game-big" style="filter:brightness(0) opacity(.8)">'+a[0]+'</span><span>Choisis son image en bas.</span>';choices=options(a,animals,x=>x[0]+'<small>'+x[1]+'</small>')}
if(game==='count'){let a=pick(['🍎','⭐','🐟','🌼']),maxCount=level==='facile'?5:level==='difficile'?10:8,n=1+Math.floor(Math.random()*maxCount);answer=String(n);q='<span>☝️ Compte les images une par une.</span><span class="game-big">'+a.repeat(n)+'</span><span>Combien en vois-tu ? Touche le bon chiffre.</span>';choices=options(answer,Array.from({length:maxCount},(_,i)=>String(i+1)),x=>x)}
if(game==='puzzle'){let nums=shuffle(['1','2','3','4']);answer='1';q='<span>🔢 Range les chiffres dans l’ordre.</span><span>Commence par toucher le chiffre <b>1</b>, puis 2, 3 et 4.</span>';choices=nums.map(x=>({value:x,label:x}))}
if(game==='sound'){let a=pick(animals);answer=a[1];q='<span class="game-big">🔊</span><span>Écoute le cri de l’animal et devine qui c’est !</span><button class="action" id="soundHint" type="button">🔉 Réécouter le cri</button>';choices=options(a[1],animals.map(x=>x[1]),x=>x)}
if(game==='colors'){let a=pick(colors);answer=a[1];q='<span>🌈 Trouve cette couleur :</span><span class="game-big">'+a[0]+'</span><span>Touche le rond de la même couleur.</span>';choices=colors.map(x=>({value:x[1],label:x[0]+'<small>'+x[1]+'</small>'}))}
if(game==='logic'){let set=pick(logicSets);answer=set[5];q='<span>🪄 Regarde les images. Elles se répètent dans le même ordre.</span><span class="game-big">'+set.slice(0,5).join(' ')+' ❓</span><span>Quelle image vient ensuite ?</span>';choices=options(answer,[...new Set(logicSets.flat())],x=>x)}
if(game==='diff'){let a=pick(animals),b=pick(animals.filter(x=>x[0]!==a[0]));answer=b[0];q='<span>🔍 Regarde bien les trois images.</span><span class="game-big">'+a[0]+' '+a[0]+' '+b[0]+'</span><span>Deux sont pareilles. Touche celle qui est différente.</span>';choices=options(answer,[a,b,...shuffle(animals.filter(x=>x[0]!==a[0]&&x[0]!==b[0])).slice(0,2)].map(x=>Array.isArray(x)?x[0]:x),x=>{let an=animals.find(a=>a[0]===x);return x+'<small>'+(an?an[1]:'')+'</small>'})}
if(game==='maze'){const route=['🐰','🌳','🌼','🧺','🥕'];const names={'🌳':'arbre','🌼':'fleur','🧺':'panier','🥕':'carotte','🐸':'grenouille'};answer=route[mazeStep+1];const target=route[mazeStep+1];q='<span>🐰 Aide le lapin à aller jusqu’à sa carotte !</span><span class="game-big" style="font-size:clamp(25px,7vw,38px)">🐰 ➜ 🌳 ➜ 🌼 ➜ 🧺 ➜ 🥕</span><span style="font-size:19px;font-weight:800">Étape '+(mazeStep+1)+' sur 4</span><span style="font-size:21px;font-weight:900;color:#167b79">Touche : '+names[target]+' '+target+'</span><span>Choisis cette image parmi celles en bas.</span>';choices=options(answer,['🌳','🌼','🧺','🥕','🐸'],x=>x+'<small>'+names[x]+'</small>')}
$g('gameQuestion').innerHTML=q;$g('gameChoices').innerHTML=choices.map(x=>'<button class="game-choice" type="button" data-answer="'+String(x.value).replace(/"/g,'&quot;')+'">'+x.label+'</button>').join('');
$g('gameChoices').querySelectorAll('[data-answer]').forEach(btn=>btn.addEventListener('click',()=>check(btn.dataset.answer)));
const hint=$g('soundHint');if(hint)hint.addEventListener('click',()=>{const animal=animals.find(x=>x[1]===answer);const cries={lion:'Roar ! Roar !',éléphant:'Prrrr ! Prrrr !',singe:'Ouh ouh ah ah !',grenouille:'Coa coa !',lapin:'Je fais de petits bonds !',panda:'Grrr !',renard:'Yip yip !',pingouin:'Coin coin !'};const clue=cries[animal[1]]||'Écoute bien ce cri !';if('speechSynthesis'in window){speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(clue);utterance.lang='fr-FR';speechSynthesis.speak(utterance)}else{$g('gameFeedback').textContent='Indice sonore : '+clue}});
}
function check(value){if(locked)return;
if(game==='puzzle'){if(value===String(round+1)){round++;$g('gameFeedback').textContent='Bien joué ! Le '+value+' est à sa place.';if(round===4){finish(true,'Puzzle terminé !');return}locked=true;$g('gameNext').style.display='inline-block';$g('gameNext').textContent='Placer le suivant ➜';}else{$g('gameFeedback').textContent='Cherche le numéro '+(round+1)+' 😊'}return}
if(game==='maze'){const expected=['🌳','🌼','🧺','🥕'][mazeStep];if(value===expected){mazeStep++;if(mazeStep===4){finish(true,'Bravo ! Le lapin est arrivé à sa carotte ! 🥕');return}locked=true;$g('gameFeedback').textContent='🎉 Bravo ! Tu as trouvé. Appuie sur « Continuer ».';$g('gameNext').style.display='inline-block';$g('gameNext').textContent='Continuer ➜';return}else{$g('gameFeedback').textContent='😊 Ce n’est pas cette image. Regarde le mot et le grand chemin, puis réessaie.';return}}
const ok=value===answer;finish(ok,game==='sound'?'Tu as reconnu l’animal !':'Tu as trouvé !');}
function memory(){round=0;matched=0;flipped=[];const pairCount=level==='facile'?4:level==='difficile'?8:6;deck=shuffle(animals.slice(0,pairCount).flatMap((a,i)=>[{id:i,face:a[0]},{id:i,face:a[0]}]));$g('gameRound').textContent='Trouve les '+pairCount+' paires';$g('gameQuestion').innerHTML='🧠 <b>Retourne 2 cartes.</b><br>Essaie de trouver les 2 mêmes animaux !';$g('gameFeedback').textContent='';$g('gameNext').style.display='none';$g('gameChoices').innerHTML=deck.map((x,i)=>'<button class="game-choice" data-card="'+i+'" style="min-height:78px">❔</button>').join('');$g('gameChoices').querySelectorAll('[data-card]').forEach(btn=>btn.addEventListener('click',()=>flip(+btn.dataset.card,btn)));}
function flip(i,btn){if(locked||btn.disabled||flipped.some(x=>x.i===i))return;btn.textContent=deck[i].face;btn.disabled=true;flipped.push({i,btn});if(flipped.length===2){locked=true;if(deck[flipped[0].i].id===deck[flipped[1].i].id){flipped.forEach(x=>{x.btn.textContent=deck[x.i].face+' ✓';x.btn.style.background='#d9f7df'});matched++;flipped=[];locked=false;if(matched===(level==='facile'?4:level==='difficile'?8:6)){stars++;try{localStorage.setItem('mpmGamesStars',String(stars))}catch(e){}showStars();$g('gameFeedback').textContent='Magnifique ! Toutes les paires sont trouvées ! ⭐';$g('gameNext').style.display='inline-block';$g('gameNext').textContent='Rejouer';}}else{setTimeout(()=>{flipped.forEach(x=>{x.btn.textContent='❔';x.btn.disabled=false});flipped=[];locked=false},850)}}}
let level='facile';
/* Lancement direct sur chaque tuile : évite les soucis de délégation tactile sur mobile. */
window.mpmStartGame=id=>{if(!titles[id])return;start(id)};
root.querySelectorAll('[data-game]').forEach(card=>{card.type='button';card.addEventListener('pointerup',event=>{event.preventDefault();event.stopPropagation();start(card.dataset.game)},{passive:false});card.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();if(game!==card.dataset.game||$g('gameStage').style.display==='none')start(card.dataset.game)})});
root.querySelectorAll('[data-level]').forEach(b=>b.addEventListener('click',()=>{level=b.dataset.level;root.querySelectorAll('[data-level]').forEach(x=>x.classList.toggle('active',x===b));}));
$g('gameMenu').addEventListener('click',()=>{$g('gameStage').style.display='none';$g('gameHome').style.display='block';showStars()});
$g('gameNext').addEventListener('click',()=>{if(game==='music'){locked=false;music();return}if(['balloons','bubbles','frogjump','carrace'].includes(game)){locked=false;arcade(game);return}if(game==='memory'){memory();return}if(game==='jigsaw'){locked=false;jigsaw();return}if(game==='puzzle'&&round<4){locked=false;$g('gameNext').style.display='none';$g('gameFeedback').textContent='';$g('gameRound').textContent='Étape '+(round+1)+' sur 4';$g('gameQuestion').textContent='Trouve le numéro '+(round+1);$g('gameChoices').querySelectorAll('button').forEach(b=>b.disabled=false);return}if(game==='maze'&&mazeStep<4){locked=false;round++;next();return}round++;if(round>=5){$g('gameFeedback').textContent='🎉 Bravo ! Tu as terminé cette série. Tu peux rejouer pour gagner encore des étoiles.';$g('gameNext').textContent='Rejouer';$g('gameNext').onclick=()=>{round=0;score=0;$g('gameNext').onclick=null;next()};return}next()});
showStars();
})();