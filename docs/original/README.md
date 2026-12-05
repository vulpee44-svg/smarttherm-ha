# SmartTherm HA Integration — v0.1.0 experimental

Prototip de custom integration pentru Home Assistant OS. Nu este add-on, nu necesită Docker și nu este publicat în HACS. Nu a fost instalat pe HAOS-ul utilizatorului.

## Instalare în HAOS

1. Fă un backup. Deschide directorul de configurare Home Assistant (prin File editor / Samba / Studio Code Server, dacă ai deja unul instalat).
2. Extrage arhiva și copiază directorul `custom_components/smarttherm` în directorul `custom_components` din configurația HA. Calea finală trebuie să fie `/config/custom_components/smarttherm/manifest.json` (unele editoare afișează `/homeassistant` pentru același director). Nu suprascrie alte integrări.
3. Repornește Home Assistant Core. În Settings → Devices & services → Add integration caută `SmartTherm (Experimental)`.
4. Alege **DEMO** întâi. Apar un card climate și senzori simulați. Schimbă temperatura și Heat/Off/Auto; nu există conexiune la centrală. Valoarea temperaturii camerei este fixă, Auto este doar o etichetă simulată, nu execută un program real. Starea demo se resetează după reload/restart.
5. Modul **Cloud — experimental read-only** oferă formular email/parolă și încearcă numai HTTPS către hostul OCSTAT, fără redirect și fără fallback HTTP. Nu încerca repetat dacă eșuează. Nu trimite aici parole, tokenuri sau capturi cu acestea. Această opțiune este nevalidată live; se poate opri chiar dacă aplicația originală funcționează. Nu există control real în această versiune. În cazul unui răspuns proprietar `##...`, configurarea se oprește intenționat.
6. Pentru card: dashboard → Edit dashboard → Add card → Thermostat → selectează entitatea DEMO. În cloud apar doar senzori dacă răspunsurile sunt recunoscute. Numele exacte ale entităților sunt atribuite de Home Assistant.

## Ce există și ce lipsește

- DEMO: entitate climate nativă, țintă 5–35 °C în pași de 0,5 °C, Heat/Off/Auto, stare simulată, senzori temperatură/mod și cerere încălzire.
- Cloud: formular cont; client experimental numai HTTPS, cu lista de dispozitive și validare strictă a stării normalizate JSON. Nicio comandă reală de scriere. Lista este limitată la prima pagină (12 dispozitive), cu filtrul din aplicație. Nu folosește IP/MAC pentru autentificare.
- APK-ul folosește HTTP:80 în cod. Suportul HTTPS, răspunsurile reale, autentificarea, eventualul `userid_phoneid`, token refresh și tipul de termostat nu au fost validate. Câmpul `getDeviceStatus` poate conține un mesaj proprietar în loc de JSON. Parserul de cadre verifică antetul, nu interpretează payload-uri nedovedite. Nu există client TCP push.
- Starea încălzirii este cererea raportată de termostat, nu confirmarea fizică a arzătorului. Valorile ambigue/offline nu sunt interpretate ca activare a încălzirii. Senzorii devin indisponibili când actualizarea eșuează.
- Parola nu este persistată de integrare; dacă setup reușește, tokenul și ID-ul contului sunt în config entry, adică în datele/backupurile HA. Protejează aceste fișiere. Nu există reautentificare automată; pentru un token expirat elimină și adaugă din nou integrarea.
- Nu include fișierele APK, datele personale, parola Wi-Fi, autentificări reale, cod de configurare a modulului Wi-Fi sau comenzi de control al centralei.

## Dovezi din cercetare

- `LoginActivity.login`: câmpuri `email`, `password`; endpoint `/ocstat/login`.
- `HeatDevicesListActivity.requestAllDeviceData`: endpoint `/ocstat/getDeviceListNew`; câmpuri `token`, `user_id`, `pageNum`, `pageSize`, `online`, `device_type`. Constructor: pagina 1, 12 elemente, filtrul `01,02,04,05,06,07,22,08,25,39`. `DeviceBeans.devices` verificat din tabela câmpurilor DEX.
- `BaseCommonBarActivity.getDeviceStatus`: token, user_id, device_id, messageId opțional; răspuns transmis către `DispatchPushMessage`. Hermes sugerează JSON, dar nu există mostre reale. Din acest motiv cloud mode este experimental și blocat pentru cadre neimplementate.
- Rapoartele anterioare: `SmartTherm-RE-Reports.zip` și `SmartTherm_Independent_Analysis.zip`. Documentația Home Assistant: https://developers.home-assistant.io/docs/core/entity/climate/ ; https://developers.home-assistant.io/docs/config_entries_config_flow_handler/ ; https://developers.home-assistant.io/docs/integration_fetching_data/ .

## Teste

Din directorul proiectului, cu Python 3.11+ și aiohttp instalat: `python -m unittest discover -s tests -v`. Testele folosesc răspunsuri simulate, fără rețea și fără Home Assistant. Compilarea sintactică: `python -m compileall -q custom_components tests`. Nu echivalează cu testarea instalării în HAOS sau cu validarea API-ului.

## Următoarele versiuni

1. Confirmarea HTTPS cu certificat valid, fără transmitere de secrete prin HTTP; verificarea unui răspuns redactat de login și listă, identificarea modelului și a formatului de stare.
2. Decodor de stare verificat cu mostre și testarea monitorizării live, fără scrieri.
3. Control nativ climate real (temperatură, manual, off, schedule) numai după verificarea compatibilității și confirmarea stării după comandă. Nu activa automat scrieri la instalare. Limite conform modelului, fără modificarea protecțiilor centralei.
4. Boost cu durată confirmată, holiday, program săptămânal, sincronizare cu aplicația, eventual HACS.
