# Ranking-dades

Catàleg públic de novetats de Ranking per a HBO Max, Apple TV+ i SkyShowtime (Espanya). No conté dades personals, preferències ni valors de credencials.

## Fonts

- TMDB / JustWatch: estrenes i temporades, disponibilitat per subscripció.
- Movie of the Night — Streaming Availability: altes al catàleg quan la font en proporciona la data.
- OMDb: IMDb, Rotten Tomatoes i Metacritic, quan estan disponibles.

El workflow genera `data/novetats.json` i conserva l'històric. Les dates d'alta i d'estrena es mantenen separades. Les respostes parcials es marquen explícitament.

## Configuració

El workflow `Actualitzar Ranking - Plataformes addicionals` està en mode manual per a la primera prova. Configurar els secrets `TMDB_API_KEY`, `STREAMING_API_KEY` i `OMDB_API_KEY` (opcional). No desar claus al repositori. No publicar dades personals.

## Proves

```bash
python -m unittest discover -s scripts
```

La cobertura real i la quota de les API s'han de validar abans d'activar el calendari setmanal. No és una API de seguiment personal i no modifica altres projectes.
