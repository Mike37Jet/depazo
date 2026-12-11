# 0022. Copias de las fotos de Marketplace en Supabase Storage

- **Estado:** Aceptada
- **Fecha:** 2026-12-10

## Contexto
depazo guarda solo la URL de la foto de cada anuncio. Las de Facebook Marketplace son URLs firmadas del CDN (`*.fbcdn.net`), con una fecha de vencimiento en el parámetro `oe=`: en las capturas del 2026-11-14 vencían a los **4 días**. Una URL solo se renueva si el anuncio vuelve a aparecer en una ingesta, y sin sesión Marketplace solo muestra lo más reciente. Por eso, del día 4 al 14 (cuando se retira el anuncio) la tarjeta queda sin foto. Las fotos de iCasas, arriendos.ec y Plusvalía no caducan.

## Decisión
La ingesta **guarda una copia** de la foto de cada anuncio de Marketplace mientras su URL sigue vigente, y la app muestra esa copia.
- **Copia:** descarga la foto una vez, solo desde hosts `*.fbcdn.net` por https, sin redirecciones, con hasta 5 MB y 15 s. La reduce con **Pillow** a una miniatura WebP de 640 px de ancho como máximo; al recodificarla se eliminan los metadatos.
- **Almacenamiento:** bucket público `listing-photos` de **Supabase Storage**, en `marketplace/<id del anuncio>.webp`. Sube con la clave secreta de Supabase (`DEPAZO_SUPABASE_SECRET_KEY`), que vive **solo en el Mac**, nunca en Vercel ni en `VITE_*`. Sin esa clave, la ingesta funciona como antes, con la URL de Facebook.
- **Uso:** el anuncio se guarda con la URL pública de la copia. Si ya tiene copia, no se vuelve a descargar. Si la copia falla, se guarda la URL de Facebook y se reintenta en la próxima ejecución en que aparezca el anuncio. Vale igual para las capturas de la extensión.
- **Borrado:** al retirar un anuncio (14 días sin verse) se borra su copia. Una **limpieza diaria** (`depazo prune-photos`, desde la ingesta programada) borra las copias que no correspondan a un anuncio activo.

## Alternativas consideradas
- **Pedir de nuevo cada anuncio a Facebook para refrescar la URL**: multiplica las peticiones a `facebook.com` y rompe el límite del ADR 0020.
- **Refrescar la foto al abrir el anuncio desde la app**: llega tarde (la foto sirve para decidir si abrirlo), Vercel usa IPs de centro de datos que Facebook bloquea, la extensión no existe en el teléfono y la URL nueva vuelve a caducar.
- **Ocultar las fotos vencidas**: es solo cosmético; no recupera ninguna foto.

## Consecuencias
- Las fotos de Marketplace se ven mientras el anuncio esté activo. Las ya vencidas antes de este cambio no se recuperan.
- Unas 20 a 50 descargas al día al CDN de Facebook (no a `facebook.com`) y, con anuncios de 14 días, unos 15 a 35 MB en Storage, dentro del plan gratuito (1 GB).
- Se guardan copias de fotos de anunciantes. Es un proyecto personal sin fines comerciales; las copias se borran con el anuncio y no llevan metadatos.
- Nueva dependencia: Pillow. Nuevo secreto en `~/.config/depazo/env`. El bucket se crea a mano en Supabase.
