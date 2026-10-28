# Smart Taka v15 - akaunti ya admin: jina, namba na kumbukumbu ya mabadiliko

## Sheria (zilizothibitishwa kwenye skrini halisi)
- Kila admin (wa kawaida na super admin) ana tab mpya "Akaunti yangu": anabadili JINA lake mwenyewe bila idhini ya mtu.
- Admin wa kawaida HAWEZI kubadili namba yake (ndiyo anayotumia kuingia na kupokea msimbo wa kubadili password): anamwomba super admin.
- Super admin (tab ya Admins, kitufe "Hariri") anabadili jina na namba ya admin wa kawaida; kabla ya kuhifadhi namba mpya
  anaonyeshwa uthibitisho "kutoka A kuwa B" (kosa la tarakimu lingemfungia admin nje).
- Super admin hawezi kubadili namba ya super admin mwingine wala yake mwenyewe kupitia "Hariri".
- Super admin kubadili namba YAKE: anaandika namba mpya + password yake ya sasa, kisha msimbo wa SMS unatumwa kwenye namba MPYA
  (hakuna anayeweza kujifungia nje kwa kosa la tarakimu). Password isiyo sahihi: majaribio 10, kisha subiri dakika 15.
- Kila mabadiliko yanaandikwa: nani, kwa nani, lini, kutoka lipi kuwa lipi (jedwali "Mabadiliko ya hivi karibuni", super admin tu).
  Pia kuongeza, kuondoa na kurejesha admin kunarekodiwa.

## Kuweka kwenye PC
Toa zip juu ya project (Replace), anzisha upya. Meza mpya (`audit_logs`, `phone_change_otps`) zinatengenezwa zenyewe.
Hakuna `pip install` wala `npm install`.

## Kuweka kwenye Render (tovuti iliyo hewani)
Faili hizi 11 zinapaswa kufika GitHub: kisha Render inajijenga yenyewe. Hakuna mpangilio mpya wa kuweka kwenye Render
na database ya Neon inatengeneza meza mpya yenyewe baada ya deploy.
SMS ya msimbo wa kubadili namba inahitaji SMS_PROVIDER halisi (meseji au briq) kwenye Render.
