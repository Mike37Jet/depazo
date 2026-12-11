# 0023. Verificación de anuncios de Plusvalía desde la pestaña vigía

- **Estado:** Aceptada
- **Fecha:** 2026-12-10
- **Modifica a:** 0021

## Contexto
La vigilancia del ADR 0021 solo recarga la primera página del listado. Un anuncio que el anunciante finaliza deja de verse, pero depazo lo retira recién a los **30 días** (la vida útil por defecto), así que la app muestra durante semanas departamentos que ya no existen. Al abrirlos, Plusvalía responde **HTTP 410** con "Este aviso ya no está publicado – Fue finalizado por el anunciante" (comprobado el 2026-12-10 en un navegador real). Las fichas (`/propiedades/clasificado/…`) no están prohibidas en el `robots.txt` de Plusvalía.

## Decisión
En cada ciclo, después de leer el listado, la extensión **revisa hasta 3 fichas** en la misma pestaña vigía, de una en una, y vuelve al listado.
- **Qué revisar lo decide la Mac.** La extensión manda al host `com.depazo.capture` un mensaje `depazo.verification` versión 1 con los resultados de la tanda anterior y pide la siguiente. El host aplica los resultados y responde `{"ok":true,"retired":…,"confirmed":…,"due":[{externalId,url}]}`. Primero van los anuncios activos de Plusvalía que algún usuario guardó, después los vistos hace más tiempo; solo los que no se vieron en las últimas 24 h.
- **Un content script lee cada ficha** y la clasifica:
  - `offline`: tiene el bloque "Este aviso ya no está publicado".
  - `published`: tiene título y su `canonical` coincide con la URL.
  - `unrecognized`: cualquier otra cosa.
- **Efecto:** `offline` retira el anuncio en el momento; `published` renueva su `last_seen_at`, lo que además evita retirarlo por los 30 días; `unrecognized` no cambia nada. **Ante la duda nunca se retira.**
- Se aplican las mismas reglas del ADR 0021: horario de 07:00 a 22:00, interruptor encendido y un plazo de un minuto por ficha. Si una ficha no informa en ese plazo, la vigilancia se detiene hasta que el dueño pulse "Reanudar". Sin conexión, o si el host no responde, se salta la tanda.
- Los resultados que no llegaron a entregarse esperan en `chrome.storage.local` y viajan en el mensaje siguiente.

## Alternativas consideradas
- **Pedir las fichas desde la Mac con httpx:** Cloudflare desafía a todo cliente que no sea un navegador (ADR 0021), y el proyecto no evade protecciones.
- **Bajar la vida útil de Plusvalía:** se retirarían anuncios vigentes que simplemente quedaron fuera de la primera página.
- **Botón manual "Ya no está disponible":** sirve, pero obliga al usuario a abrir el anuncio para descubrirlo. Queda como complemento posible.

## Consecuencias
- Con 3 fichas por ciclo y unos 45 ciclos al día se revisan unas 135 fichas diarias; los favoritos se revisan primero.
- Son unas 3 cargas de página más cada 20 minutos en el navegador del dueño, todavía a baja frecuencia.
- La pestaña vigía también puede estar en `/propiedades/clasificado/`, así que se la reconoce por esos dos prefijos.
- Si Plusvalía cambia su HTML, las fichas salen `unrecognized` y no se retira nada: el sistema falla del lado seguro.
