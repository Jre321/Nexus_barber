## Bot de Telegram: Agendamiento Barbería (Supabase + Gemini)

Este proyecto crea un agente en Telegram que interpreta mensajes (con GenAI/Gemini) y **agenda citas insertando únicamente en la tabla `appointment`**, validando primero disponibilidad.

### Requisitos

- Python 3.10 - 3.12 (recomendado para Gemini)
- Un bot de Telegram creado con BotFather (token)
- Un proyecto Supabase con la tabla `appointment`
- API Key de Gemini (Google GenAI)

> Nota: en Python 3.14 puede fallar `google-generativeai` por dependencias de `protobuf`.
> Si usas 3.14, puedes poner `DISABLE_GENAI=true` y el bot seguirá funcionando con extracción por regex.

### Instalación

1) Crea y activa un entorno virtual.

2) Instala dependencias:

```bash
pip install -r requirements.txt
```

3) Crea tu `.env`:

```bash
cp .env.example .env
```

4) Completa en `.env`:

- `TELEGRAM_BOT_TOKEN`
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `GEMINI_API_KEY`
- `DEFAULT_SITE_ID` (y opcional `DEFAULT_EMPLOYEE_ID`)
- `DEFAULT_CUSTOMER_ID`
- `APPOINTMENT_DEFAULT_STATE` y opcional `APPOINTMENT_STATE_CANDIDATES` (coma separado)

5) Ejecuta el bot:

```bash
python -m app.main
```

### Flujo esperado (ejemplo)

Cliente: “Hola necesito un corte de cabello a las 12:00pm”

Agente:
- interpreta fecha/hora/servicio
- revisa choques en `appointment`
- si hay disponibilidad: inserta en `appointment` y confirma
- si no hay: pide que elija otro horario

### Notas de base de datos

Este bot **solo escribe en `appointment`**. Lee (opcionalmente) `services`, `employee`, `working_hours` y `blocked_time` para calcular duración y disponibilidad si habilitas `ENABLE_WORKING_HOURS_CHECK=true`.

