# Visor con pestañas y actualización automática

## Qué trae

| Archivo | Qué hace |
|---|---|
| `index.html` | Página única con pestañas: Asunción, Concepción y Pilar |
| `actualizar_niveles.py` | Baja el nivel de cada día de la DMH y lo pone en los CSV |
| `.github/workflows/actualizar.yml` | Hace que GitHub corra el programa solo, 2 veces por día |
| `niveles.csv`, `concepcion/niveles.csv`, `pilar/niveles.csv` | Los mismos CSV, ya actualizados al 20/12/2026 |

Las páginas viejas `pilar/index.html` y `concepcion/index.html` no se tocan y siguen andando.

## Cómo subirlo (desde la web de GitHub, sin instalar nada)

1. Entrar al repositorio en github.com.
2. **Add file → Upload files**.
3. Arrastrar **todo el contenido** de esta carpeta (incluida la carpeta `.github`).
   - Si Windows no muestra `.github`, crear el archivo a mano:
     **Add file → Create new file**, nombre `.github/workflows/actualizar.yml`, y pegar su contenido.
4. **Commit changes**.
5. Ir a **Settings → Actions → General → Workflow permissions** y elegir
   **Read and write permissions**. Guardar.
6. Ir a **Actions → Actualizar niveles del rio → Run workflow** para probarlo.

Desde ahí se actualiza solo todos los días.

## Links directos a cada ciudad

- `.../monitor-hidrologico-paraguay/#asuncion`
- `.../monitor-hidrologico-paraguay/#concepcion`
- `.../monitor-hidrologico-paraguay/#pilar`

## Sumar otra ciudad

1. Crear su carpeta con su `niveles.csv`.
2. Agregar un bloque en `CIUDADES` dentro de `index.html`.
3. Agregar una línea en `CIUDADES` dentro de `actualizar_niveles.py`, con su código DMH.
4. Sumar el CSV a la línea `git add` del archivo `.yml`.
