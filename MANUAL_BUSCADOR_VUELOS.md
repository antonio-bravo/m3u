# ✈️ Guía y Manual del Buscador Inteligente de Vuelos

Buscador automatizado de tarifas reales en **Google Flights** sin costes de API, sin suscripciones y sin límites de pago.

Permite buscar vuelos de **Ida y Vuelta**, especificar **equipaje de cabina y bodega**, y **comparar precios si decides regresar desde una ciudad europea diferente** (vuelos multidestino / *open-jaw*).

---

## 🛠️ Requisitos e Instalación

El error que experimentaste (`externally-managed-environment` / PEP 668) se debe a que las versiones modernas de Python instaladas con Homebrew en macOS protegen el sistema contra instalaciones globales no controladas.

**Ya hemos dejado instaladas todas las librerías necesarias en tu entorno de Homebrew y en el entorno virtual (`.venv`).**

Si alguna vez necesitas reinstalarlas manualmente en tu Mac, el comando exacto es:

```bash
python3 -m pip install --break-system-packages fast-flights selectolax primp typing_extensions
```

*(O activando tu entorno virtual si lo prefieres: `source .venv/bin/activate && pip install fast-flights selectolax primp typing_extensions`)*.

---

## 🚀 Cómo Ejecutar el Programa

Desde tu terminal, en la carpeta del proyecto (`~/git/m3u`), puedes ejecutar el script directamente con `python3`:

### 1. Búsqueda Completa (Ida, Vuelta, Maletas y Ciudades Alternativas)

Este es el comando que ejecutaste, el cual ya funciona perfectamente:

```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date 2026-12-26 \
  --return-date 2027-02-06 \
  --return-cities ARN CPH MAD BCN AMS TRN \
  --carry-on 1 \
  --checked-bags 0
```

### 2. Parámetros Disponibles

| Parámetro | Descripción | Ejemplo | Valor por defecto |
| :--- | :--- | :--- | :--- |
| `--origin` | Código IATA del aeropuerto de origen | `--origin EZE` | `EZE` (Buenos Aires) |
| `--destination` | Código IATA del destino principal de ida | `--destination ARN` | `ARN` (Estocolmo) |
| `--same-city-only` | **Ida y vuelta a la misma ciudad** (restringe el regreso estrictamente a `--destination`, ej. EZE ⇄ ARN) | `--same-city-only` | Desactivado (compara también ciudades alternativas) |
| `--one-way` | **Por trayecto / Solo ida** (evalúa solo el tramo de ida sin retorno) | `--one-way` | Desactivado |
| `--max-stops` | **Límite máximo de escalas totales** (ej. 1 o 2 para vuelos rápidos) | `--max-stops 2` | Sin límite |
| `--sort-by` | **Criterio de ordenación inicial**: `stops` (menos escalas), `duration` (menor duración), `price` (más barato), `pareto` (frontera de Pareto), `best` (equilibrio) | `--sort-by pareto` | `stops` |
| `--date` | Fecha base de salida de ida (`YYYY-MM-DD`) | `--date 2026-12-26` | `2026-12-26` |
| `--date-start` | Límite inicial de fechas de salida (intervalo flexible) | `--date-start 2026-12-24` | *Ninguno* |
| `--date-end` | Límite final de fechas de salida (intervalo flexible) | `--date-end 2026-12-28` | *Ninguno* |
| `--flex-days` | Margen de días flexibles alrededor de `--date` (ej. ±2 días) | `--flex-days 2` | `0` |
| `--return-date` | Fecha base de regreso (`YYYY-MM-DD`) | `--return-date 2027-02-06` | *Ninguna (Solo ida)* |
| `--return-start` | Límite inicial de fechas de regreso (intervalo flexible) | `--return-start 2027-02-04` | *Ninguno* |
| `--return-end` | Límite final de fechas de regreso (intervalo flexible) | `--return-end 2027-02-08` | *Ninguno* |
| `--return-flex-days` | Margen de días flexibles alrededor de `--return-date` | `--return-flex-days 2` | `0` |
| `--return-cities` | Lista de aeropuertos para comparar el vuelo de regreso | `--return-cities ARN CPH MAD BCN AMS TRN` | `ARN CPH MAD BCN AMS FCO` |
| `--carry-on` | Maletas de cabina / mano de hasta 10 kg | `--carry-on 1` | `1` |
| `--checked-bags` | Maletas facturadas en bodega (hasta 23 kg) | `--checked-bags 1` | `0` |
| `--hubs` | Hubs europeos para evaluar conexiones económicas | `--hubs MAD BCN AMS FCO` | `MAD BCN AMS FCO` |
| `--latam-hubs` | Hubs sudamericanos para partir billete y abaratar costes | `--latam-hubs GRU SCL` | `GRU SCL` (São Paulo y Santiago) |
| `--currency`, `-c` | **Código ISO de 3 letras de la divisa / moneda** (ej: `EUR`, `USD`, `GBP`, `PEN`, `ARS`, `COP`, `MXN`, `BRL`, `CLP`, `CAD`) | `--currency EUR` | `USD` |
| `--max-results` | Número máximo de opciones detalladas a incluir en la tabla HTML | `--max-results 100` | `100` (evita archivos pesados) |
| `--output` | Nombre del informe HTML a generar | `--output comparador_vuelos.html` | `comparador_vuelos.html` |

---

## 📖 Más Ejemplos de Uso

### Ejemplo A: Intervalo de Fechas Flexible con Límites de Inicio y Fin
Encuentra los días más baratos dentro de una ventana de tiempo fijando las fechas límites:
```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date-start 2026-12-24 \
  --date-end 2026-12-28 \
  --return-start 2027-02-04 \
  --return-end 2027-02-08 \
  --return-cities ARN CPH MAD BCN AMS \
  --carry-on 1 \
  --checked-bags 0
```

### Ejemplo B: Fecha Base con Margen de Días Flexibles (ej. ±2 días)
```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date 2026-12-26 --flex-days 2 \
  --return-date 2027-02-06 --return-flex-days 2 \
  --carry-on 1
```

### Ejemplo C: Ida y Vuelta Exclusivamente a la Misma Ciudad (`EZE ⇄ ARN`)
Si no deseas regresar desde otra ciudad y quieres evaluar únicamente el viaje redondo directo/estándar a Estocolmo:
```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date 2026-12-26 --flex-days 2 \
  --return-date 2027-02-06 --return-flex-days 2 \
  --same-city-only \
  --carry-on 1 \
  --max-stops 2 \
  --sort-by stops
```

### Ejemplo D: Por Trayecto / Solo Ida (`EZE ➔ ARN`)
Si prefieres comprar los vuelos por tramos separados o solo necesitas el viaje de ida:
```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date 2026-12-26 --flex-days 2 \
  --one-way \
  --carry-on 1 \
  --sort-by duration
```

### Ejemplo E: Rutas con Mínimas Escalas y Menor Duración (Evitar 4-6 escalas)
Filtra estrictamente combinaciones que no superen 1 o 2 escalas en todo el viaje y prioriza vuelos rápidos:
```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date 2026-12-25 --flex-days 2 \
  --return-date 2027-02-05 --return-flex-days 2 \
  --return-cities ARN MAD BCN AMS \
  --max-stops 2 \
  --sort-by stops \
  --carry-on 1 \
  --output comparador_vuelos.html
```

### Ejemplo F: Búsqueda Inteligente con Escalas en Sudamérica (São Paulo / Santiago)
Los buscadores convencionales suelen calcular billetes directos de una sola compañía (`EZE -> ARN`), cuyos precios pueden superar los $1,650 USD en temporada alta. Con `--latam-hubs GRU SCL`, el script busca automáticamente si partir el viaje con un salto regional (`EZE -> GRU`) y un vuelo transatlántico competitivo (`GRU -> ARN`) ahorra dinero:

```bash
python3 flight_finder.py \
  --origin EZE \
  --destination ARN \
  --date 2026-12-25 \
  --return-date 2027-02-05 \
  --return-cities ARN MAD BCN \
  --latam-hubs GRU SCL \
  --carry-on 1 \
  --output comparador_vuelos.html
```

---

## 🎛️ Filtros y Ordenación en el Informe HTML

El informe generado cuenta con una barra de control interactiva para alternar instantáneamente sin tener que volver a consultar los vuelos:

1. **Modalidad / Trayecto**:
   - `Todos`: Muestra todas las combinaciones encontradas.
   - `🔄 Misma Ciudad (EZE ⇄ ARN)`: Muestra únicamente los vuelos redondos a la misma ciudad de destino.
   - `🔀 Vuelta Alternativa (Open-Jaw)`: Muestra las combinaciones volviendo desde Madrid, Barcelona, Ámsterdam, etc.
   - `🌎 Escalas Latam (GRU/SCL)`: Muestra los billetes combinados con escala regional en Brasil o Chile.
2. **Límite de Escalas**:
   - Botones rápidos: `Todas`, `🎯 ≤ 1 escala`, `≤ 2 escalas`, `≤ 3 escalas`.
3. **Criterio de Ordenación**:
   - `🎯 Menos Escalas`: Pone al principio los vuelos directos o con 1 sola escala.
   - `⚡ Menor Duración`: Ordena por menor tiempo total de vuelo (horas).
   - `💰 Menor Precio`: Muestra primero las tarifas más económicas.
   - `⚖️ Mejor Equilibrio`: Algoritmo que balancea precio, tiempo y escalas.
4. **Columnas de Tabla Clicables**:
   - Haz clic sobre las cabeceras `Escalas ⬍`, `Duración ⬍` o `Precio Total ⬍` para reordenar la tabla en orden ascendente o descendente al instante.

---

## 🌎 ¿Por Qué la Escala Inteligente en Sudamérica (GRU / SCL) Abarata Costes?

1. **Menores tasas e impuestos aeroportuarios**: Los vuelos internacionales que despegan desde Brasil (GRU) suelen tener tasas sustancialmente menores que los emitidos con origen exclusivo en Buenos Aires (EZE).
2. **Mayor competencia de aerolíneas transatlánticas**: Guarulhos (São Paulo) y Santiago de Chile cuentan con más de 12 aerolíneas compitiendo en rutas directas a Europa (LATAM, Air France, KLM, TAP, Iberia, Lufthansa, Swiss, ITA, British Airways, etc.).
3. **Billetes partidos (*Split Ticketing*)**: Comprar el tramo de aproximación regional (ej. con LATAM o Gol por ~$300-$340 USD) y el tramo transatlántico por separado (ej. ~$880 USD) suma ~$1,230 USD, ahorrando entre **$300 y $450 USD por persona** frente al billete único directo de Google Flights.
4. **Enlaces separados listos para reservar**: El informe HTML incluye botones independientes para cada tramo (`Tramo 1: EZE → GRU` y `Tramo 2: GRU → ARN`), así como el botón de filtro rápido `🌎 Escalas Latam (GRU/SCL)`.

---

## 🖥️ Visualización del Informe HTML

Al finalizar la búsqueda, el programa genera un informe HTML interactivo (`comparador_vuelos.html`) con:
* **Fichas comparativas de precios por cada ciudad de regreso** (mostrando el ahorro exacto frente a volver desde Estocolmo).
* **Filtros rápidos interactivos** por ciudad y tipo de billete.
* **Buscador en tiempo real** por aerolínea o escala.
* **Botón desplegable de desglose de tramos** con horarios exactos, escalas y tipo de avión.
* **Enlaces directos a metabuscadores y aerolíneas**: Acceso en 1 clic con fechas y aeropuertos ya configurados a **Google Flights**, **Skyscanner**, **KAYAK**, **Momondo**, **Kiwi.com**, **eDreams**, **Trip.com**, **Turismocity** y la web oficial de **Plus Ultra**.

Para abrir el informe en tu Mac, ejecuta:
```bash
open comparador_vuelos.html
```
o haz doble clic sobre el archivo en el Finder.

---

## 🔴 ¿Por Qué Plus Ultra no suele aparecer en Google Flights?

1. **Distribución comercial e inventario**: Plus Ultra Líneas Aéreas no distribuye todo su inventario a través del sistema ITA Matrix / NDC de Google Flights. Comercializa sus plazas principalmente a través de su propia web oficial ([plusultra.com](https://www.plusultra.com)), agencias mayoristas/GDS (Amadeus/Sabre) y agencias online (OTAs como eDreams, Destinia, Trip.com, Viajes El Corte Inglés).
2. **Frecuencias específicas (no diarias)**: Entre Ezeiza (EZE) y Madrid (MAD), Plus Ultra opera entre 2 y 4 frecuencias semanales en días rotativos (habitualmente miércoles y domingos).
3. **Cierre de Amadeus Self-Service**: Amadeus cerró recientemente su portal público gratuito Self-Service para particulares, orientando su plataforma exclusivamente a empresas (Enterprise). Por ello, el motor de scraping directo de Google Flights integrado en el script es la única vía 100% gratuita, en tiempo real y sin costes de suscripción.
4. **Metabuscadores y portales integrados**: En la cabecera del informe y en cada tarjeta dispones de botones directos a **Skyscanner**, **Kiwi.com**, **Turismocity** (`https://www.turismocity.com.ar/vuelos`) y **Plus Ultra Oficial** con fechas y aeropuertos listos para comparar en vivo en 1 clic.

---

## 🧳 Integración con Duffel Flights API (Opcional)

Si dispones de un token de acceso a **Duffel** (plataforma NDC moderna para desarrolladores con sandbox gratuita), el script ahora lo soporta de forma nativa:

```bash
python3 flight_finder.py \
  --origin EZE \
  --destination MAD \
  --date 2026-12-27 --flex-days 3 \
  --return-date 2027-02-05 --return-flex-days 3 \
  --same-city-only \
  --max-stops 1 \
  --carry-on 1 \
  --sort-by pareto \
  --duffel-token "tu_token_aqui" \
  --output comparador_vuelos.html
```

O configurarlo como variable de entorno:
```bash
export DUFFEL_TOKEN="tu_token_aqui"
```

El script consultará automáticamente la API de Duffel (creando un *Offer Request* con tus trayectos y fechas), parseará las tarifas y las mezclará en la tabla comparativa y en la frontera de Pareto junto a Google Flights.

---

## ⚡ Integración con RapidAPI (`flights-sky.p.rapidapi.com`) (Opcional)

Si te suscribes a la API de Skyscanner en RapidAPI (**Flights Scraper Sky** / `flights-sky.p.rapidapi.com`), el script también lo soporta nativamente:

```bash
python3 flight_finder.py \
  --origin EZE \
  --destination MAD \
  --date 2026-12-27 --flex-days 3 \
  --return-date 2027-02-05 --return-flex-days 3 \
  --same-city-only \
  --max-stops 1 \
  --carry-on 1 \
  --sort-by pareto \
  --rapidapi-key "TU_RAPIDAPI_KEY" \
  --output comparador_vuelos.html
```

O como variables de entorno:
```bash
export RAPIDAPI_KEY="TU_RAPIDAPI_KEY"
export RAPIDAPI_HOST="flights-sky.p.rapidapi.com"
```


