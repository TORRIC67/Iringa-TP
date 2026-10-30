# Smart Taka v16 - app inayosakinishwa (PWA)

Mteja anaweza kuweka tovuti kwenye skrini ya simu kama app: ikoni yako, skrini kamili, na ukurasa wa
"Hakuna mtandao" mtandao ukikatika. Hakuna Play Store wala ada; inatumia anwani yako ya sasa ya https.

## Kuweka
1. Toa zip juu ya project (Replace). Hakuna `npm install` mpya.
2. KWENYE RENDER (tovuti iliyo hewani), muhimu: kwenye huduma ya FRONTEND (static site) -> Environment, ongeza:
       VITE_APP_NAME = Taka Pay          (jina litakalokaa chini ya ikoni kwenye simu)
   (hiari: VITE_APP_SHORT_NAME = Taka Pay, herufi 12 au chini). Bila hiyo jina litakuwa "Smart Taka".
3. Push kwenye GitHub, Render ijijenge. Jina la manifest linatengenezwa wakati wa build (`npm run build`).
4. Hakikisha: fungua `https://<frontend-yako>.onrender.com/manifest.webmanifest` na `/sw.js`.
   Zote mbili zinapaswa kuonyesha maandishi (si ukurasa wa kuingia). Kisha `/icons/icon-192.png` iwe picha.

## Kusakinisha kwenye simu
- Android (Chrome): ndani ya app bonyeza kitufe cha kupakua (juu kulia) au Mipangilio, kisha "Sakinisha kwenye simu".
  Au menu ya Chrome (nukta tatu) -> "Install app".
- iPhone (Safari): Share (mraba wenye mshale) -> "Add to Home Screen". (Safari haina kitufe cha kusakinisha.)

## Ikoni
Ikoni ni alama ya jani ya kijani (ile ile ya mfumo). Ukiweka logo yako kwenye `backend/brand/logo.png`:
    backend\.venv\Scripts\python.exe make_pwa_icons.py --logo
kisha commit mafaili ya `frontend/public/icons` na deploy. Simu zilizokwisha kusakinisha zinahifadhi ikoni ya zamani
hadi app iondolewe na kusakinishwa upya.

## Usalama wa service worker (`frontend/public/sw.js`)
Haigusi maombi ya API wala yoyote isiyo GET; haihifadhi kurasa wala data za mteja; inahifadhi tu mafaili ya build
(`/assets/`) na ukurasa wa "hakuna mtandao". Kurasa hufunguliwa kutoka mtandaoni kwanza, kwa hiyo toleo jipya
linaonekana mara moja. Ukibadilisha faili hilo, ongeza namba ya `VERSION`.
