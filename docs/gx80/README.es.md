# NOVA para la GX80 · Guía del fork

[Guía en inglés](../../GX80-LAB.md) · [Detalles técnicos de 1.3](build-13.md) · [Pruebas en GitHub](https://github.com/lpla/nova/actions/workflows/gx80-simulator.yml?query=branch%3Alab%2Fgx80)

El trabajo de este fork está en [`lab/gx80`](https://github.com/lpla/nova/tree/lab/gx80). La rama predeterminada `main` conserva la base de [NOVA](https://github.com/frxncyyy/nova). Si descargas la rama equivocada te faltarán el laboratorio y la herramienta de compilación.

**Todavía no hay una versión del fork para instalar en la cámara.** Puedes probar los menús y las recetas sin conectar la GX80. También puedes compilar el componente de NOVA para una cámara con firmware Panasonic 1.3 y comprobar los resultados en el ordenador. Mantén los archivos generados fuera de la SD.

| Quiero… | Qué necesito | Qué compruebo |
| --- | --- | --- |
| [Probar los menús](#simulador-de-escritorio) | Git, Python 3.12, Make y Clang | Favoritos, Recientes, navegación y recuperación de ajustes |
| [Probar la ejecución ARM](#simulador-arm) | LLVM, LLD y las dependencias de Unicorn | El mismo simulador ejecutado como código ARM, con objetivos y periféricos simulados |
| [Compilar para 1.3](#compilar-para-firmware-13) | LLVM, LLD, NumPy y seis archivos públicos verificados | Conversión, enlace y comparación de dos compilaciones |
| [Revisar una corrección](#correcciones-y-contribuciones) | La rama de la corrección y su prueba | El caso mínimo y cómo proponer el cambio por separado |

## Clonar la rama correcta

En el Mac necesitas las herramientas de línea de comandos de Xcode y, para los ejemplos de instalación, Homebrew. En Ubuntu 24.04 instala Git antes de clonar. Elige un directorio nuevo. Los pasos siguientes parten de `developer/`, dentro de este clon.

```sh
git clone --branch lab/gx80 --single-branch https://github.com/lpla/nova.git nova-gx80-lab
cd nova-gx80-lab/developer
git status --short --branch
git rev-parse HEAD
```

Si ya tienes este clon, entra en `developer/` y verifica la rama y el commit. Evita mezclar un directorio de trabajo anterior o un paquete ZIP con esta copia.

### Preparar macOS

```sh
brew install python@3.12 llvm lld
export PATH="$(brew --prefix llvm)/bin:$(brew --prefix lld)/bin:$PATH"
"$(brew --prefix python@3.12)/bin/python3.12" -m venv .venv
```

### Preparar Ubuntu 24.04

```sh
sudo apt-get update
sudo apt-get install -y git make python3.12-venv clang-18 llvm-18 lld-18
export PATH="/usr/lib/llvm-18/bin:$PATH"
python3.12 -m venv .venv
```

Para cualquiera de los tres recorridos activa el entorno con `. .venv/bin/activate`. Al abrir otra terminal basta con volver a `developer/`, repetir la línea `export PATH=…` de tu plataforma y activar el entorno. Cada recorrido es independiente.

## Compilar para firmware 1.3

### Por qué fallaba

En un clon limpio hemos reproducido el `mksites refused` de la [incidencia #76](https://github.com/frxncyyy/nova/issues/76). El comando heredado `FW=13 ./build.sh` intenta regenerar la tabla que permite restaurar el estado anterior en un reinicio. Primero busca `decrypted_v12loader/program.plaintext.bin` y necesita además datos de 1.2 y 1.3 que no se distribuyen en Git. El script oculta el error original. Por eso puede compilar para 1.2 y detenerse antes de compilar para 1.3.

También hay un fallo independiente de las dependencias. La [PR #45](https://github.com/frxncyyy/nova/pull/45) explica cómo el conversor podía confundir constantes de la tabla de restauración con direcciones. La [PR #72](https://github.com/frxncyyy/nova/pull/72) protege esa tabla e incorpora cambios de vídeo. Aquí usamos la corrección de clasificación de la #45 y conservamos la tabla original de 68 entradas.

La [herramienta del fork](../../developer/tools/port13/gx80_lab.py) combina esa corrección con las [respuestas de conversión registradas por seiry](https://github.com/seiry/nova-zh-cn/pull/7). Trabaja en un directorio temporal con el código de cámara del último commit local, `HEAD`. Los cambios sin confirmar quedan fuera aunque ya hayas hecho `git add`. Si has modificado el código, haz un commit en tu rama local antes de comprobarlo.

### Descargar y comprobar los datos públicos

```sh
. .venv/bin/activate
python3 --version
clang --version
ld.lld --version
llvm-nm --version
llvm-objcopy --version
python3 -m pip install --only-binary=:all: -r requirements-fw13.txt
python3 tools/port13/test_gx80_lab.py
python3 -I tools/port13/gx80_lab.py fetch
```

Deben pasar seis pruebas y aparecer `Verified 6 public inputs`. La descarga guarda cinco archivos de seiry y uno de zsavajji en `out/gx80-fw13/inputs/`. El script comprueba la huella SHA-256 de cada uno al descargarlos y antes de usarlos. La compilación ejecuta código Python de esos proyectos. Puedes revisar [los commits exactos, los archivos y las comprobaciones](build-13.md#provenance-and-trust) antes de continuar.

Para poder repetir la compilación si deja de estar disponible un fork, conserva en local una copia de ese directorio `inputs/` junto con el identificador del commit y su informe. Puedes restaurarlo en la misma ruta de otro clon de esa revisión y omitir `fetch`. El script volverá a verificar las seis huellas.

### Compilar dos veces

Desde aquí ya se puede trabajar sin red. Usa nombres nuevos para conservar cada comparación. Si `first` y `second` ya existen, cámbialos en todo el bloque.

```sh
python3 -I tools/port13/gx80_lab.py build first
python3 -I tools/port13/gx80_lab.py build second
cmp out/gx80-fw13/first/payload.arm out/gx80-fw13/second/payload.arm
cmp out/gx80-fw13/first/V13_REWRITE.tsv out/gx80-fw13/second/V13_REWRITE.tsv
cmp out/gx80-fw13/first/report.json out/gx80-fw13/second/report.json
cat out/gx80-fw13/first/report.json
git status --short
```

Los tres `cmp` deben terminar en silencio con código 0. En un clon limpio, `git status --short` también queda vacío.

- `report.json` identifica la revisión, herramientas, huellas de entrada y salida, tamaños, orden de enlace y margen en cada región de memoria. El campo `hardware_tested` sigue en `false`.
- `V13_REWRITE.tsv` detalla **703 cambios**. Son 692 direcciones, 7 codificaciones y 4 ajustes de distribución en memoria. Espera `0 unresolved`. El script comprueba los valores y su clasificación, además del recuento.
- `payload.arm` contiene el componente enlazado para comparar. El registro también muestra otro tamaño, el de `NOVA.BIN`. El proceso descarta ese segundo archivo y los temporales. No construye una tarjeta, un instalador ni una actualización de Panasonic.

### Referencia para comparar

En el [commit 226059a](https://github.com/lpla/nova/commit/226059a605593727ed71e96d7e5aaadb9e60ea31) obtuvimos los siguientes resultados. En cada entorno coincidieron las dos compilaciones. Compara primero con el mismo código y las mismas herramientas. El binario de otra revisión, incluido el lanzamiento original de NOVA, puede ser distinto.

| Entorno | `payload.arm` | Margen antes de la zona reservada | Margen FAR |
| --- | ---: | ---: | ---: |
| Mac Intel con LLVM 23.1.8 | 627 576 bytes | 62 976 bytes | 1 904 bytes |
| [Ubuntu 24.04 con LLVM 18](https://github.com/lpla/nova/actions/runs/53066389361/job/164323304328) | 634 680 bytes | 55 808 bytes | 1 904 bytes |

[Huellas SHA-256 completas](build-13.md#reference-result). Los márgenes corresponden a regiones distintas y no se suman. En el Mac quedaron avisos sobre cuatro variables sin usar, `lease_n`, `was_open`, `as_any_t` y `fn_saved_u`.

**Qué queda pendiente.** El conversor utiliza respuestas ya registradas y comprueba que la tabla de restauración sigue intacta. No vuelve a obtenerla a partir de las imágenes de Panasonic. Hace falta revisar por separado cualquier cambio que afecte a esas direcciones o añada nuevos puntos de modificación. La prueba de enlace tampoco confirma el arranque, el apagado ni la lectura de un objetivo real.

### Si algo falla

| Mensaje o síntoma | Qué revisar |
| --- | --- |
| No aparece la herramienta | Ejecuta `git branch --show-current` y `pwd`. Debes estar en `lab/gx80` y dentro de `developer/`. |
| `mksites refused` | Estás siguiendo el proceso de investigación original. Usa los dos bloques de esta guía desde un clon limpio. |
| Falta NumPy, LLD o el destino ARM | Repite el `export PATH` correspondiente, activa `.venv` y comprueba `command -v clang` y las versiones. El compilador del enlace se busca por nombre en el `PATH`. |
| `Missing` o `Unexpected SHA-256` | Repite `fetch` con conexión. Si la huella sigue sin coincidir, para y revisa el origen. Una caché válida de esta revisión funciona sin conexión. |
| `already exists` | Usa un par de nombres nuevos. Conserva los informes previos. |
| `stale`, `unresolved`, tabla o inventario modificados | Conserva el primer error. El caso `0xfff000` aparecía al incluir el código de escritorio en la conversión. Es la pila del simulador. La herramienta ya separa `host/`. Investiga cualquier nueva discrepancia antes de cambiar las huellas. |
| Faltan símbolos o se supera un límite | Revisa la lista de módulos y el compilador. Mantén las comprobaciones de memoria y evita forzar la conversión. |
| `cmp` encuentra diferencias | Compara los informes, el inventario y las versiones de las herramientas. Repite desde un clon limpio con el mismo commit. |

## Simulador de escritorio

Con el entorno activado, ejecuta desde `developer/` lo siguiente. El simulador nativo también funciona por separado con Clang, Make y Python, sin instalar las dependencias de 1.3 o de Unicorn.

```sh
make -j2 CC=clang test
python3 host/desk.py --temporary
```

Se abrirá el navegador en una dirección local. Si prefieres abrirla tú, añade `--no-browser` y usa la URL que aparece en la terminal. **Control+C** detiene el servidor. Cerrar la pestaña lo deja en marcha. El modo temporal conserva los cambios al pulsar **Reiniciar** y los descarta al terminar el servidor.

## Simulador ARM

```sh
. .venv/bin/activate
python3 -m pip install --only-binary=:all: -r requirements-arm.txt
make -j2 CC=clang unicorn
python3 host/desk.py --arm --temporary
```

Unicorn ejecuta el simulador `out/arm-lab.bin`, con menús y periféricos simulados. **El archivo `payload.arm` de 1.3 no se ejecuta en esta prueba.** Los objetivos de Make llamados `arm-check`, `arm-build` y `arm-test` corresponden a otro entorno de investigación para 1.2 y requieren datos adicionales.

## Qué probar en ambos simuladores

### Recetas por objetivo

1. Empieza con una sesión temporal. El zoom 12–32 mm a 18 mm activa **Classic Chrome al 80 %**. Pulsa **Probar a 25 mm**. La película se mantiene.
2. Cambia al fijo de 25 mm. Debe activarse **Portra 400 al 80 %**. Se comparan el modelo y los extremos del intervalo focal. Dos ejemplares del mismo modelo comparten receta.
3. Baja la intensidad al 70 % y sube la calidez a +1. **Recuperar receta** restaura lo guardado sin desmontar el objetivo. Si lo haces desde el menú simulado, usa **Fine-tune → Recall lens recipe** y cierra el menú.
4. Repite el ajuste y pulsa **Guardar receta**. Alterna zoom y fijo. Pulsa **Reiniciar**. Solo el fijo conserva el 70 % y +1. Hay cuatro asociaciones posibles. **Desvincular** libera la actual.
5. Prueba **Otro fijo de 25 mm**. Si no tiene asociación se mantiene el color. Una Live LUT activa bloquea el cambio automático de película. Desactívala y recupera la receta para volver a probar.
6. Selecciona una película a mano. Tu elección tiene prioridad y no sobrescribe la receta. Al cambiar de objetivo o reiniciar se puede recuperar de nuevo la asociación guardada.

La detección simulada espera lecturas estables, modo P o A y menú cerrado. **El lector real de 1.3 permanece desactivado.** Para habilitarlo hay que comparar varios arranques con cada objetivo, el zoom a distintas focales y ambos a 25 mm, además del estado de disparo. Las pruebas actuales no requieren tocar la cámara.

### Favoritos, Recientes y Live LUT

- Pulsa **F** o la estrella para marcar y desmarcar la selección. Hay 48 favoritos para películas y otros 48 para LUT. Al llenar la lista tendrás que quitar una marca para añadir otra.
- Pulsa un nombre guardado para situar el cursor. **DISP** previsualiza, **Atrás** cancela y **SET** confirma. En la lista normal, confirmar la entrada ya activa la desactiva.
- Marca una LUT y cancela la vista previa. Debe estar en Favoritos y seguir fuera de Recientes. Aplícala, elige otra y vuelve a la primera. Aparecerá delante sin duplicarse. Cada historial conserva ocho entradas.
- En la lista completa, **←** y **→** o un deslizamiento horizontal sobre una LUT cambian de grupo sin aplicarla. Durante la vista previa, las flechas comparan entradas contiguas.
- Si cambias de catálogo, un elemento ausente o ambiguo puede quedar oculto y seguir ocupando su plaza. El nombre y el origen identifican el archivo. Sustituir su contenido bajo el mismo nombre puede alterar el color.

### Guardado y recuperación

Para conservar los ajustes entre sesiones usa `make run` o `make run-arm`. Las tarjetas virtuales se guardan por separado en `out/card-mac/` y `out/card-arm/`. Cada una admite una sesión a la vez. El tiempo virtual avanza con las acciones. Cierra el menú y, si queda un cambio pendiente, usa **Estado del simulador → Avanzar 1,5 s**.

En una sesión temporal, abre **Pruebas de tarjeta y apagado**, activa **Tarjeta virtual no disponible** e intenta cargar otra película. El color anterior debe mantenerse. Desbloquea la tarjeta y repite. **Reiniciar** espera al guardado. **Apagar sin guardar y arrancar** permite comprobar que se recupera lo último que se escribió.

Al guardar se verifica `NOVA.NEW` antes de actualizar `NOVA.CFG`. Al arrancar se comprueba primero `NOVA.CFG` y después la copia de recuperación. Si fallan las dos, cierra el servidor y conserva el directorio completo para revisarlo. Puedes seguir probando con `--temporary`. Evita mezclar tarjetas o ajustes reales con el laboratorio.

### Tablas originales y traducción opcional

Un clon limpio usa LUT sintéticas y los menús internos en inglés. Los controles del navegador están en español. Las tablas generadas permiten comprobar las transiciones. Para valorar el color de un JPEG hace falta una prueba fotográfica.

Si ya tienes el ZIP de [NOVA 1.0.0](https://github.com/frxncyyy/nova/releases/tag/v1.0.0), ejecuta `python3 host/pack.py /ruta/al/archivo.zip`. El importador valida el paquete local de 326 tablas y escribe `out/NOVALUTS.BIN`. Tiene prioridad sobre `host/data/NOVALUTS.BIN`. Solo se cuenta la prueba del paquete original si su huella coincide con la de esa versión.

Para los menús internos en español instala las dependencias del simulador ARM y usa `python3 host/spanish.py /ruta/NotoSans-Regular.ttf /ruta/NotoSansSymbols2-Regular.ttf` con las [fuentes Noto](https://github.com/notofonts/noto-fonts/tree/ffebf8c1ee449e544955a7e813c54f9b73848eac). El resultado queda en `host/data/NOVALANG.BIN`. Parte del menú sigue en inglés. Reinicia el servidor tras cambiar los archivos.

## Correcciones y contribuciones

Cada [corrección independiente](../../GX80-LAB.md#standalone-fixes) parte de la base original. Se pueden revisar por separado el fallo de lectura de otra LUT, la identificación de archivos al volver a leer la tarjeta y el salto al grupo anterior. El [registro de propuestas](../../GX80-LAB.md#what-goes-into-this-fork) enlaza las incidencias, aportaciones de otros forks y pruebas pendientes.

Antes de proponer un cambio, anota el caso mínimo, el resultado esperado y el observado. Incluye sistema, arquitectura, commit, versiones y pruebas ejecutadas. Para cambios de cámara, añade los márgenes de memoria y los dos informes de compilación. Separa los resultados de escritorio, ARM, enlace 1.3 y cámara. Quita rutas personales, números de serie y datos de usuario. Conserva en local los volcados, los archivos de la SD y los binarios.
