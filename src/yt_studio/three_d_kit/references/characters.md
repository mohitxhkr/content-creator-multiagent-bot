# 🔓 TECH UNLOCKED
### Telegram: @techunlockedai

# Character sheet (all options)

`python3 tools/cast.py "roles" [--seed N]` gives a ready random cast. Roles: beti beta maa papa dadi dada bahu chacha mukhiya sadhu dulhan naukar bhoot_aurat bhoot_aadmi bhoot_dulhan.

```js
naam:{
 gender:'f'|'m', age:.2,            // .14-.24 child, .3-.6 adult, .7-.95 old (wrinkles, height, body follow age)
 scale:1, build:1, skin:'gora|gehua|saanwla|gehra' (or '#hex'); ghosts: 'bhoot|raakh|neela|peela'
 face:{w:.72-.90, h:.95-1.12, jaw:-.02-.15 (higher = pointed chin), cheek:.02-.10, chin:.02-.09},
 eyes:{size:.98-1.18, gap:.30-.335, y:.10, iris:'#4a2410', lash:true},
 nose:{len:.18-.31, w:.85-1.25, tip:.03-.08}, lips:{full:.75-1.25, color:null}, brows:{thick:.8-1.4, color},
 blush:.3-.75, freckles:0-8 (per cheek), mole:true, bindi:{size:.05,color}, sindoor:true, tilak:'#e8641b',
 hair:{style:'do_pony|do_choti|choti|jooda|bob|khula|bikhra|chhote|ganja', color, fringe:true, part:true, ribbon:'#hex', gajra:true, phool:'#hex'},
 moustache:'bada|chhota', beard:'halki|chhoti|lambi',
 head:{type:'pallu|pagdi|topi', base, accent, motif, border},     // pallu = saree/dupatta over the head
 wrap:{base, accent, motif, rolls:2-5},                            // thick dupatta rolls round the neck
 dress:{type:'kurta|sherwani|saree|lehenga|frock', base, accent, motif, border, sleeve},
 jewel:{nath:'chhoti|badi', jhumka, tikka, haar, bangles:['#hex',...]}, glasses:true,
 // ghost:
 ghost:true, veins:true, claws:true, fangs:true, jagged:true, wide:true, stitched:true
}
```
Motifs: `buti phool bandhani leheriya checks patti polka plain`.

**Turn a normal person into a ghost in one shot:** in that shot's actor add
`look2:{skin:'raakh',ghost:true,eyes:{size:1.08,iris:'#ffd23a',gap:.315,y:.10},veins:true,fangs:true,claws:true,jagged:true,wide:true}`. Clothes stay the same, so the viewer knows who it is.

**Expressions:** neutral sad cry scared shocked angry smile laugh evil suspicious thinking relieved blank dead. See them with `render.py reel1 expr <id>`.

**Poses:** hang point pointUp stop wave mouth chest pray hold scared reach hips ears knock lamp count.

**Design tips**
- One strong main colour per person, different for everyone. The hero is the brightest.
- Bright clothes read well at night; avoid black, navy or dark brown on the living.
- Region: change clothes and colours (laal-paar saree, bandhani odhni and pagdi, checked gamchha wrap, white topi and kurta).
- The scariest ghost looks like someone from the family. Keep one normal detail, such as the bindi or the nath.
- Need something new (chasma shape, nau-gaj saree, mask)? Add it in `engine/char.js` next to the similar item, then re-check the cast sheet.

---
# 🔓 TECH UNLOCKED
