# 🔓 TECH UNLOCKED
### Telegram: @techunlockedai

# script.json
```json
{"title":"...", "ratio":"9:16", "lang":"hi", "lead":0.1,
 "voices":{"narr":{"voice":"hf_alpha","speed":1.1,"pitch":1.1}},
 "lines":[{"id":"L1","char":"narr","hi":"देवनागरी","text":"Roman caption","gap":0.25}],
 "music":{"mood":"khauf|udaas|raaz","db":-15,"mute":[["L11-0.25","L11.5+.6"]],"end":"L12.6+2.4"},
 "sfx":[{"at":"L9","type":"boom","db":-6}]}
```
- `char` must match a character id in story.js for lip-sync. Use `narr` for narration (nobody's mouth moves) and `"off":true` for a voice from outside.
- `ratio` 9:16 or 16:9. `lang` is the language code of the voiceover (hi, en, bn, mr, ta...).
- `gap` = pause after the line (used by the free voice and by separate character files).
- `voices`, `speed`, `pitch`, `fx` are only for the free voice. Voices: `hf_alpha hf_beta` (female), `hm_omega hm_psi` (male). Child = pitch 1.16, old woman = 0.88.
- `"cap":false` hides the caption of a line. `"tail":1.5` at the top level adds time after the voice.
- **Time references** work everywhere: `"L4"` = start of the line, `"L4.2"` = its 3rd word, `"L4.2+.3"` = 0.3 s later, or plain seconds.
- SFX types: boom hit heartbeat creak knock whoosh riser drip steps payal thunder whisper scream sting wind paper bell. A `riser` ends exactly at its time. Own recording: `{"at":"L3","file":"sfx/x.mp3","db":-8}` (path inside the project). Own music: `"music":{"file":"bgm.mp3"}`.
- Use 1 sound for every 1-2 shots, quiet ones at -12 to -17 db, only 2-3 loud ones (-4 to -7).

# story.js
```js
export default{ characters:{...}, props:{/* own props */}, shots:[
 {at:0, set:'chaukhat', light:'diya', cam:{on:'pihu',size:'cu',ang:14,push:.88}, actors:[{id:'pihu',pos:[0,0,4.6],expr:'neutral',exprTo:'scared',exprAt:'L1.3'}]},
 ...]}
```
Units: adult height ≈ 6, child ≈ 4.6. Floor y=0, +z comes toward the camera, `rot` in degrees (0 = facing camera). Exact timings inside a shot are seconds from its start, or a time reference.

**Shot:** `at` (when it starts) · `set` + `setOpts` · `light` · `exposure` · `actors` · `props` · `cam` · `capTop` · `fadeIn/fadeOut` · `cutBlack` (seconds or reference) · `do(ctx)` for custom animation · `keySide:-1` puts the light on the other side.

**cam:** `on` character id or `[x,y,z]` · `size` ecu cu mcu ms full wide, or a number = visible height · `ang` side angle, `angTo` · `el` up/down angle, `elTo` · `push` .60-.95 zoom in, 1.1+ pull out · `roll`,`rollTo` · `dx dy dxTo dyTo` · `onTo:[x,y,z]`,`toAt`,`toDur` to travel to another point · `shake` .3-1 · `hit` a shock at that time.

**Actor:** `pos rot` · `expr exprTo exprAt exprDur` · `look:[side,up]` -1..1, `lookTo lookAt` · `head:[turn,up,tilt]`, `headTo headAt headDur` (radians, ±.3 is a lot) · `pose poseTo poseAt poseDur` · `tear` 0-1 or true · `tremble` · `shake` · `lean` · `noBlink steady` for a dead stare · `move:{to:[x,y,z],at,dur,walk:true,rot}` · `look2` changes the look for this shot.

**Sets:** `chaukhat` house front at night, step top y=.35 up to z 2.9, `setOpts:{open:0-1, wall, door}` · `kamra` room, `{eent:true, wall, razai, charpai:false}` · `gali` village lane with lights · `peepal` old tree outside the village · `haveli` arches · `rasoi` kitchen · `khaali` plain colour for inserts, `{color}`.
Vary sets and wall colours between videos. Build a new set in `engine/sets.js` when the story needs one.

**Lights:** diya raat chaand bhoot laal subah. Small change: `lightOver:{kp:2,rim:'#ff0000'}`.

**Props:** `{type,id,pos,rot:[deg],scale,o:{}}` with diya lantern chappal door toran tulsi matka charpai sandook aaina chulha roti khat ped baalPile, and `feet` (`o:{skin,claws,ulte,payal,chappal:{base,strap},hem:{motif,base,accent,border}}`).
Own prop: `props:{ghadi:({THREE,V,P},o)=>{...return group}}`, then use `type:'ghadi'`.

**do(ctx):** runs every frame. `ctx.prop('id')`, `ctx.char('id').handWorld(0)` (0 = right hand), `ctx.set.open(k)`, `ctx.st` seconds in shot, `ctx.u` 0..1, `ctx.at('L4.2')`, `ctx.ez`, `ctx.lerp`.
```js
// lantern in the hand
do:({prop,char})=>{const h=char('pihu').handWorld(0),l=prop('lt');l.position.copy(h);l.position.y-=.92;}
// door opens slowly
do:({set,st,ez})=>set.open(ez(st/1.5))
```

**Framing in 16:9:** `size` still means visible height and width = 1.78 x size; `wideZoom` on a shot (default .92) moves the camera nearer or farther only in 16:9.
**Framing in 9:16:** visible width = 0.56 x `size`. Two faces side by side need size 7+. For "ghost behind the child", raise the ghost and use `dy` so both faces show (last shot of `example/story.js`).

---
# 🔓 TECH UNLOCKED
