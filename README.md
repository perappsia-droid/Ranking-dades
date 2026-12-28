# Ranking-dades

Catàleg públic de novetats de Ranking per a HBO Max, Apple TV+ i SkyShowtime (Espanya). No conté dades personals, preferències ni valors de credencials.

## Fonts

- TMDB / JustWatch: estrenes i temporades, disponibilitat per subscripció.
- Movie of the Night — Streaming Availability: altes al catàleg quan la font en proporciona la data.
- OMDb: IMDb, Rotten Tomatoes i Metacritic, quan estan disponibles.

El workflow genera `data/novetats.json` i conserva l'històric. Les dates d'alta i d'estrena es mantenen separades. Les respostes parcials es marquen explícitament.

## Configuració

El workflow `Actualitzar Ranking - Plataformes addicionals` s'executa cada dimarts a les 06:00 UTC, i també manualment. Configurar els secrets `TMDB_API_KEY`, `STREAMING_API_KEY` i `OMDB_API_KEY` (opcional). No desar claus al repositori. No publicar dades personals.

## Proves

```bash
python -m unittest discover -s scripts
```

La primera prova es va completar amb les tres API; les notes que no retorna la font queden buides. La cobertura de catàleg no és necessàriament exhaustiva. No és una API de seguiment personal i no modifica altres projectes.

## Cartells (v13)
El workflow setmanal també actualitza `data/posters.json`, índex públic de rutes de cartells TMDB. Es reutilitzen els cartells coneguts, es dedupliquen les temporades per ID i es consulten fins a 300 identificadors nous per execució. L'acció manual `Actualitzar només cartells Ranking` no consulta Movie of the Night ni OMDb. L'índex llegeix Estrenes però no modifica aquell repositori.
