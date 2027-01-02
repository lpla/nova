# NOVA para la GX80 · Guía del fork

[Guía en inglés](../../GX80-LAB.md) · [Detalles técnicos de 1.3](build-13.md) · [Pruebas en GitHub](https://github.com/lpla/nova/actions/workflows/gx80-simulator.yml?query=branch%3Alab%2Fgx80)

El trabajo de este fork está en [`lab/gx80`](https://github.com/lpla/nova/tree/lab/gx80). La rama predeterminada `main` conserva la base de [NOVA](https://github.com/frxncyyy/nova). Si descargas la rama equivocada te faltarán el laboratorio y la herramienta de compilación.

**Todavía no hay una versión del fork para instalar en la cámara.** Puedes probar los menús y las recetas sin conectar la GX80. También puedes compilar el componente de NOVA para una cámara con firmware Panasonic 1.3 y comprobar los resultados en el ordenador. Mantén los archivos generados fuera de la SD.

| Quiero… | Qué necesito | Qué compruebo |
| --- | --- | --- |
| [Probar los menús](#simulador-de-escritorio) | Git, Python 3.12, Make y Clang | Favoritos, Recientes, navegación y recuperación de ajustes |
| [Probar el reinicio](restart.es.md) | Dos compilaciones 1.3 y Unicorn | Diario de cambios de película y restauración de ajustes de cámara, PR #46 y #49 |
| [Ensayar una sesión de fotos](shooting.es.md) | Simuladores y, en otra fase, una GX80 de pruebas | Disparador, guardado, precauciones con el grano y revisión de RAW+JPEG |
| [Probar los controles de fotografía](photo.es.md) | Simulador nativo o ARM y copias locales | Pausa de color, ajustes por película, Fn, indicador, reproducción y XMP |
| [Analizar una ráfaga](grain-timing.es.md) | Perfil de diagnóstico de 1.3 | Tiempo por pase, informe de ráfaga con referencia y cambios automáticos de Lumix a Rough |
| [Identificar dos objetivos](lens.es.md) | Perfil de diagnóstico de 1.3 | Lectura del modelo, extremos, dial y modo sin aplicar ajustes |
| [Probar la ejecución ARM](#simulador-arm) | LLVM, LLD y las dependencias de Unicorn | El mismo simulador ejecutado como código ARM, con objetivos y periféricos simulados |
| [Compilar para 1.3](#compilar-para-firmware-13) | LLVM, LLD, NumPy y seis archivos públicos verificados | Conversión, enlace y comparación de dos compilaciones |
| [Probar pantalla y webcam](restoration.es.md) | Ambos componentes de 1.3 y Unicorn | Devolución de pantalla, reinicio del codificador y estado del vídeo al parar |
| [Revisar una corrección](#correcciones-y-contribuciones) | La rama de la corrección y su prueba | El caso mínimo y cómo proponer el cambio por separado |

## Monitor de RAM opcional

La [guía de diagnóstico](ram.es.md) explica cómo leer la pantalla, cancelar y distinguir un fallo de reserva de la fragmentación. El [protocolo y los comandos de compilación](ram.md) describen el perfil experimental para 1.3. La serie recorre cuatro estados de color con webcam y los mismos cuatro sin ella. En una GX80 con `b5c3f6c`, tres visitas a la portada conservaron el mayor bloque y la comparación breve terminó correctamente. Una transferencia más larga falló por USB tras 635 JPEG recibidos. Con las [correcciones de pantalla y vídeo](restoration.es.md), la cámara confirmó la parada y volvió a disparar, pero se omitió un fotograma. Evita depender de la webcam prolongada.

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
cmp out/gx80-fw13/first/payload.sym out/gx80-fw13/second/payload.sym
cmp out/gx80-fw13/first/V13_REWRITE.tsv out/gx80-fw13/second/V13_REWRITE.tsv
cmp out/gx80-fw13/first/report.json out/gx80-fw13/second/report.json
cat out/gx80-fw13/first/report.json
git status --short
```

Los cuatro `cmp` deben terminar en silencio con código 0. En un clon limpio, `git status --short` también queda vacío.

- `report.json` identifica la revisión, herramientas, huellas de entrada y salida, tamaños, orden de enlace y margen en cada región de memoria. El campo `hardware_tested` sigue en `false`.
- `V13_REWRITE.tsv` detalla **703 cambios**. Son 692 direcciones, 7 codificaciones y 4 ajustes de distribución en memoria. Espera `0 unresolved`. El script comprueba los valores y su clasificación, además del recuento.
- `payload.sym` es el mapa de símbolos para las [pruebas de pantalla y webcam](restoration.es.md). Consérvalo en el ordenador junto a su compilación.
- `payload.arm` contiene el componente enlazado para comparar. El registro también muestra otro tamaño, el de `NOVA.BIN`. El proceso descarta ese segundo archivo y los temporales. No construye una tarjeta, un instalador ni una actualización de Panasonic.

### Referencia para comparar

En el [commit 226059a](https://github.com/lpla/nova/commit/226059a605593727ed71e96d7e5aaadb9e60ea31) obtuvimos los siguientes resultados. En cada entorno coincidieron las dos compilaciones. Compara primero con el mismo código y las mismas herramientas. El binario de otra revisión, incluido el lanzamiento original de NOVA, puede ser distinto.

| Entorno | `payload.arm` | Margen antes de la zona reservada | Margen FAR |
| --- | ---: | ---: | ---: |
| Mac Intel con LLVM 23.1.8 | 627 576 bytes | 62 976 bytes | 1 904 bytes |
| [Ubuntu 24.04 con LLVM 18](https://github.com/lpla/nova/actions/runs/53066389361/job/164323304328) | 634 680 bytes | 55 808 bytes | 1 904 bytes |

[Huellas SHA-256 completas](build-13.md#reference-result). Los márgenes corresponden a regiones distintas y no se suman. En el Mac quedaron avisos sobre cuatro variables sin usar, `lease_n`, `was_open`, `as_any_t` y `fn_saved_u`.

Con el índice y la navegación en DISP, las dos compilaciones de [b880988](https://github.com/lpla/nova/commit/b8809880bc64894719aa03023ecbc55f61de045e) en el mismo Mac dieron **629 660 bytes**. Quedaron **60 928 bytes** de margen principal y **1 904** en FAR. La tabla de conversiones conserva los 703 cambios previstos. Las dos ejecuciones produjeron archivos idénticos al comparar `payload.arm`, `V13_REWRITE.tsv` y `report.json` por separado.

Con la comparación A/B y la reutilización de la LUT en [4ef5d66](https://github.com/lpla/nova/commit/4ef5d66cfd18258833377b04bd4cc8ad7ea494ff), las dos ejecuciones en el mismo Mac volvieron a coincidir en los tres archivos. El componente ocupa **631 716 bytes**. Quedan **58 880 bytes** de margen principal y **1 904** en FAR. Se mantienen los 703 cambios y no quedan direcciones sin resolver.

**Qué queda pendiente.** El conversor utiliza respuestas ya registradas y comprueba que la tabla de restauración sigue intacta. No vuelve a obtenerla a partir de las imágenes de Panasonic. Hace falta revisar por separado cualquier cambio que afecte a esas direcciones o añada nuevos puntos de modificación. La prueba de enlace tampoco confirma el arranque, el apagado ni la lectura de un objetivo real.

#### Compilación con los cinco controles de fotografía

La [PR 51](https://github.com/frxncyyy/nova/pull/51) aporta una [tabla de restauración generada para ambos firmwares](https://github.com/s3rcc/nova/blob/faaebeeffaaf10e20524cb4e6ab16aa5bb259d4a/developer/src/unhook_tab.inc). El conversor comprueba la huella de la tabla completa. Una prueba independiente quita la entrada de reproducción en memoria y exige recuperar exactamente la huella anterior de 68 entradas. El inventario de 703 conversiones se mantiene. El perfil 1.3 comprueba también la instrucción original antes de activar la reproducción. El comparador del segmento MPF usa bytes para evitar la dependencia externa de `__aeabi_uread4`.

Al añadir la receta de foto, el perfil de diagnóstico excedió el tope de 8 KiB para datos inicializados. En [5ffe54d](https://github.com/lpla/nova/commit/5ffe54dba929f38ff18a348ad566cc6aeacf6e25) las definiciones fijas de las filas son constantes. Los valores, encabezados dinámicos y el selector de grupos siguen siendo editables. Se mantiene la comprobación del enlazador. Se usa `-Oz` en los módulos de menús, biblioteca, recetas y reproducción de 1.3, y `-Os` en varios módulos de interfaz. Los módulos de procesado de color, grano y webcam mantienen su nivel de optimización.

Con LLVM 23.1.8 en macOS, `.data` ocupa **760 de 8.192 bytes** en ambos perfiles. La compilación normal produjo 619.932 bytes. Dos ejecuciones de diagnóstico coincidieron en componente, símbolos, informe e inventario. El componente mide 629.408 bytes y su SHA-256 es `3e5f2273f3f5f24897ea17ae0b6672d6311997e23f593927232a0419208eb1c1`. Quedan 97.792 bytes al diario en el componente y 49.664 en `NOVA.BIN`. El margen de FAR se mantiene en 1.904 bytes. Falta medir el consumo dinámico de esta versión en la cámara.

#### Margen con las cuatro mejoras

El primer intento con guardado doble rebasó el límite del diario de reinicio en caliente para `NOVA.BIN`. Ambos simuladores seguían funcionando. Conservamos la comprobación de `0x90a800`, eliminamos dos listas duplicadas de películas y LUT y redujimos los datos de cada fila de ajustes. Las pruebas abren ambos navegadores desde S9.

El [código probado](https://github.com/lpla/nova/commit/86cb909e084c3a1c668e3b0b2e6010351fa7655e) reserva memoria de animación para 64 filas de ajustes. La compilación comprueba que las páginas caben, incluida la combinación de Exposición y Enfoque. La lista independiente de LUT conserva sus 400 filas. El ahorro permite que quepa el español incluso en el `NOVA.BIN` generado en Ubuntu.

Las dos compilaciones locales y las dos de [GitHub Actions](https://github.com/lpla/nova/actions/runs/53136080252) coincidieron byte por byte dentro de cada entorno. El componente principal mide 639.888 bytes en el Mac y 647.000 en Ubuntu. Consulta las [huellas y direcciones](build-13.md#static-memory-with-both-menus-and-redundant-saves). La última columna estima lo que queda al restar los 26.100 bytes del bloque de español local. GitHub utiliza datos sintéticos.

| Entorno y región de `headroom_bytes` | Antes de cargar español | Después de cargar español |
| --- | ---: | ---: |
| Mac, `_end` del componente principal | 82.432 bytes | 56.332 bytes |
| Mac, `nova_bin_end` de `NOVA.BIN` | 34.304 bytes | 8.204 bytes |
| Ubuntu, `_end` del componente principal | 75.264 bytes | 49.164 bytes |
| Ubuntu, `nova_bin_end` de `NOVA.BIN` | 27.648 bytes | 1.548 bytes |
| Ambos, `__far_end` de FAR | 1.904 bytes | 1.904 bytes |

Los márgenes corresponden a espacios independientes. Para estudiar una combinación con la webcam en la cámara hay que medir por separado la memoria dinámica, el mayor bloque disponible, los fallos de reserva y la estabilidad del flujo. El emulador simula los periféricos. La [guía de webcam](../webcam.md#pauses-menus-and-battery) describe pausas normales al abrir menús o grabar. Una pausa aislada no demuestra agotamiento de memoria.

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

### Herramientas de fotografía

Consulta la [guía de fotografía](photo.es.md) para probar la pausa de color y los nuevos controles de la GX80.

La [escala experimental del visor](finder.es.md) se activa en Interfaz y dura hasta apagar la cámara. La guía incluye el cálculo de las zonas de encuadre, los límites de memoria y cómo comprobar el refresco del LCD y del visor.

### Recetas por objetivo

1. Empieza con una sesión temporal. El zoom 12–32 mm a 18 mm activa **Classic Chrome al 80 %**. Pulsa **Probar a 25 mm**. La película se mantiene.
2. Cambia al fijo de 25 mm. Debe activarse **Portra 400 al 80 %**. Se comparan el modelo y los extremos del intervalo focal. Dos ejemplares del mismo modelo comparten receta.
3. Baja la intensidad al 70 % y sube la calidez a +1. **Recuperar receta** restaura lo guardado sin desmontar el objetivo. Si lo haces desde el menú simulado, usa **Fine-tune → Recall lens recipe** y cierra el menú.
4. Repite el ajuste y pulsa **Guardar receta**. Alterna zoom y fijo. Pulsa **Reiniciar**. Solo el fijo conserva el 70 % y +1. Hay cuatro asociaciones posibles. **Desvincular** libera la actual.
5. Prueba **Otro fijo de 25 mm**. Si no tiene asociación se mantiene el color. Una Live LUT activa bloquea el cambio automático de película. Desactívala y recupera la receta para volver a probar.
6. Selecciona una película a mano. Tu elección tiene prioridad y no sobrescribe la receta. Al cambiar de objetivo o reiniciar se puede recuperar de nuevo la asociación guardada.

La detección simulada espera lecturas estables, modo P o A y menú cerrado. **El cambio automático de 1.3 permanece desactivado.** El panel abierto de [Objetivo D13](lens.es.md) identificó las dos ópticas en siete comprobaciones físicas. Pulsa **→** para ver la [última lectura con NOVA cerrado](lens.es.md#comprobar-el-segundo-plano). Las [dos series en cámara](lens.es.md#resultados-de-fondo-en-la-gx80) terminaron con 101 y 15 lecturas válidas y cero rechazos.

#### Al confirmar una LUT sobre una receta automática

En el simulador, elige Gold 200 a mano con el zoom. Cambia al fijo y espera a que se aplique Portra 400. En Live LUT elige Sepia con SET, baja la opacidad al 80 %, cierra el menú y espera al fin del guardado. Reinicia con el fijo y vuelve al zoom. Debes seguir viendo **Portra 400 + Sepia al 80 %**. Antes del arreglo reaparecía Gold bajo Sepia al reiniciar.

- DISP, cancelar y confirmar la vista A conservan la elección anterior. SET directo o confirmar B guarda lo que se ve. Los ajustes de intensidad, variante, balance de blancos, contraste y grano de esa combinación se conservan aparte.
- Mientras está activa la LUT, cambiar de óptica no carga otra película. Al desactivar Sepia queda Portra en esa sesión. **Recuperar receta** con el zoom vuelve a Classic Chrome. Solo **Guardar receta** sustituye la asociación. La última elección manual sigue siendo Gold.
- La tarjeta virtual guarda `lens_colour=v1,...` junto al bloque de recetas, con las identidades de película, variante y LUT y una comprobación de integridad. El campo solo existe para una combinación confirmada sobre una receta automática con base normal. Las LUT que sustituyen la película con V-Log siguen su propio flujo. Un registro dañado se rechaza antes de aplicar ajustes. Si no se puede reconstruir el par, se descarta la LUT para evitar combinarla con la película equivocada.

Se usan el guardado diferido habitual y, si está activada, la copia doble. Las pruebas de [recetas](../../developer/host/test_recipes.py) utilizan tarjetas temporales. Esta ampliación se limita al simulador, que es donde se aplican las recetas automáticas del laboratorio. La cámara 1.3 mantiene el guardado de las elecciones manuales. No copies el archivo de la tarjeta virtual a la cámara.

### Favoritos, Recientes y Live LUT

- Pulsa **F** o la estrella para marcar y desmarcar la selección. Hay 48 favoritos para películas y otros 48 para LUT. Al llenar la lista tendrás que quitar una marca para añadir otra.
- Pulsa un nombre guardado para situar el cursor. **DISP** previsualiza, **C** alterna entre el color anterior y el de prueba, **Atrás** cancela y **SET** conserva lo que estás viendo. En la lista normal, confirmar la entrada ya activa la desactiva.
- Marca una LUT y cancela la vista previa. Debe estar en Favoritos y seguir fuera de Recientes. Aplícala, elige otra y vuelve a la primera. Aparecerá delante sin duplicarse. Cada historial conserva ocho entradas.
- En la lista completa, **←** y **→** o un deslizamiento horizontal sobre una LUT cambian de grupo sin aplicarla.
- Si cambias de catálogo, un elemento ausente o ambiguo puede quedar oculto y seguir ocupando su plaza. Los favoritos siguen la ruta. Si cambia la tabla activa, el fork la desactiva y espera una nueva selección.

### Saltar a un grupo y comparar colores

| Índice de Live LUT | Vista previa de película en DISP |
| --- | --- |
| ![Índice con las diez categorías disponibles en el catálogo sintético](lut-groups.png) | ![Franja de DISP con categoría, marca y nombre de la película](preview-film.png) |

Las capturas muestran el menú de un clon limpio. El catálogo sintético tiene diez grupos y el paquete de NOVA 1.0.0 tiene once. El fondo de DISP es una imagen de prueba.

1. En **Live LUT**, toca **Grupos** debajo de la carta de color o pulsa **G** en el navegador. Si el menú está en inglés verás **Groups**. El simulador envía la pulsación AF/AE en esta pantalla. Falta comprobar el botón físico de la GX80.
2. El índice muestra cuántas LUT hay en cada grupo. Omite los grupos vacíos y coloca primero los archivos de la tarjeta si los hay. El color ámbar señala el grupo del cursor. Prueba a abrirlo desde **Favoritos** o **Recientes**. **Atrás** mantiene el filtro y recupera la posición.
3. Toca **Negativo color** (*Negative colour*) o llega con las flechas y pulsa **SET**. En la demostración volverás a la lista completa con **Agfa Ultra 100** seleccionada. La LUT aplicada y el historial siguen iguales. Para probarla pulsa **DISP**. Para activarla desde la lista pulsa **SET**.
4. En **DISP**, usa **← →** para comparar entradas contiguas. **↓** o deslizar hacia arriba avanza al siguiente grupo. **↑** o deslizar hacia abajo vuelve al anterior. En Películas se recuerda el carrete de cada categoría durante la sesión. En la lista completa de LUT se salta a la primera de cada grupo. Si filtras las LUT, la comparación queda dentro de esa lista.
5. **Atrás** o **DISP** recuperan la película, la variante, la intensidad y la LUT superpuesta que tenías al empezar. **SET** sobre B confirma la prueba y actualiza Recientes. Prueba a deslizar hacia arriba desde el centro de la franja de confirmación. Antes se podía aplicar el color por accidente. Ahora la vista previa sigue abierta.

La navegación parte de la [petición de esmuz sobre Live LUT](https://github.com/frxncyyy/nova/issues/56), las [categorías propuestas por Elaina0510](https://github.com/frxncyyy/nova/pull/29) y la [comparación de películas en DISP de MajorTon23](https://github.com/MajorTon23/nova/commit/bf8e902db8f3ab6432a27b9dc136265e890b4e74) recogida en [la integración de la GX85](https://github.com/frxncyyy/nova/issues/74). En este fork se reutilizan el selector, el historial y las tablas de color del laboratorio.

### Comparar con el color de partida

| A · Al entrar en DISP | B · Prueba |
| --- | --- |
| ![Portra 400 con variante 2 al 70 % y Sepia al 80 %](compare-a.png) | ![Classic Chrome al 70 % con la misma LUT Sepia al 80 %](compare-b.png) |

1. Activa **Portra 400**. En **Ajuste fino** elige la variante 2 y baja la intensidad al 70 %. En **Live LUT** aplica **Sepia** y baja la opacidad al 80 %. Vuelve a Películas, sitúate en **Classic Chrome** y pulsa **DISP**. Empiezas en **B**.
2. Pulsa **C** en el navegador o toca **Ver A** (*Show A*). **A** recupera toda la combinación anterior, incluida la LUT. En la franja superior verás la película o la base, la intensidad, el número de variante si es distinta de la original, la LUT y su opacidad. Con **Ver B** regresas a la prueba. El simulador también admite el evento AF/AE dentro de DISP. Queda por comprobar el botón físico.
3. Bloquea la tarjeta virtual **después** de cargar B y alterna varias veces. Las dos opciones siguen disponibles. Las flechas parten de la posición de B. Si falla la lectura de otra entrada mientras ves A, conservas A y la posición anterior. Desbloquea la tarjeta para continuar.
4. Pulsa **SET** o toca el centro de la franja inferior. En A se cierra sin añadir B a Recientes. En B se aplica la prueba. **Atrás**, **DISP** o pulsar el disparador hasta la mitad cancelan desde ambos lados. Repite la prueba desde Live LUT con una película activa.

El fondo del simulador es fijo. Las [pruebas de color](../../developer/host/test_library.py) comparan las tablas calculadas, el historial, los accesos a archivos y la recuperación de la película al salir de V-Log. Para juzgar el color final hacen falta fotografías.

**Lecturas de tarjeta.** A y B intercambian las dos tablas de respaldo que ya usaba DISP. La carta reutiliza la LUT activa cuando coinciden la entrada y la base. Antes, pasar Sepia del 100 % al 90 % y luego al 80 % abría dos veces más el archivo. Ahora son cero aperturas adicionales y las tablas resultantes coinciden para cada opacidad. Probar otra LUT que no está en memoria sí requiere leerla. El tiempo que se gana en la GX80 queda por medir.

La comparación recoge ideas de [Try Live](https://github.com/Elaina0510/nova/pull/1), la [restauración rápida de la PR 29](https://github.com/frxncyyy/nova/pull/29) y el [indicador de película del fork de la GX85](https://github.com/frxncyyy/nova/issues/74). Queda por comprobar [el tamaño y el contraste del texto](https://github.com/frxncyyy/nova/issues/53) a pleno sol. Aquí el indicador solo aparece en DISP. Para la carta se revisaron la [opacidad de la incidencia 31](https://github.com/frxncyyy/nova/issues/31) y la [caché de A墨白](https://github.com/zxy-10/lumix-gx85-by-xhs-amobai). El laboratorio conserva la tabla activa y los respaldos de la vista previa.

### LUT de tarjeta y legibilidad

**Identidad y validación (11).** La LUT activa de tarjeta guarda `lutstamp`, una comprobación de 29 bits de la tabla antes de aplicar la opacidad. Al volver a leer la tarjeta o reiniciar, una tabla distinta deja la LUT apagada. Vuelve a elegirla con SET si quieres usar el nuevo color. Si desaparece una LUT de base V-Log, se recupera la película anterior cuando sigue disponible. El navegador descarta las previsualizaciones antiguas. Los favoritos y recientes siguen la ruta. Un archivo antiguo recibe la comprobación en el siguiente guardado correcto.

Dos tablas que producen los mismos valores cuantizados pueden compartir la comprobación. Tampoco detecta todas las posibles colisiones. Cambiar solo el título o la opacidad puede dejarla intacta. El conversor comprueba tamaños, dominios completos, rangos y muestras de CUB. Para GX3 exige la firma GX3L, versión 1, 16 bytes de cabecera y 2.187 valores entre 0 y 63. Comprueba el tamaño exacto cuando la plataforma lo proporciona. Hay [casos de prueba del conversor](../../developer/host/test_cube.c).

**Lectura de menús (12).** En **Interfaz** activa **Texto grande** y **Alto contraste** por separado. Ambos vienen desactivados. La ayuda y los rótulos que caben se amplían. Las etiquetas largas se ajustan al espacio que deja el valor. El contraste aclara los textos secundarios. Comprueba el resultado en la misma página, cierra el menú y reinicia el simulador.

![Texto y contraste ampliados en ARM](large-type.png)

NOVA y S9 cortan por caracteres UTF-8 completos y reparten palabras sin espacios. Las pruebas incluyen acentos, símbolos, chino y caracteres de cuatro bytes. Si falta un glifo, verás `?`. La prueba de caracteres chinos no equivale a disponer de una traducción china ni de un paquete CJK. Para regenerar fuentes, `NOVA_NOTO_DIR` admite el directorio con las TTF de Noto Sans y Noto Sans Symbols 2, y `NOVA_MATERIAL_FONT` la ruta de Material Symbols. El uso normal del simulador y la compilación 1.3 emplean los recursos ya generados.

**Carpetas y orden (10).** Entra en **Live LUT → Grupos**. Aparece primero la raíz de la tarjeta, seguida de las carpetas con contenido y los grupos integrados. Si hay más de 12 grupos usa arriba y abajo para desplazarte por la lista. SET en un grupo mueve el cursor. SET sobre la LUT la aplica. La muestra lateral identifica la carpeta y representa los colores con 24 parches. Las capturas proceden de una tarjeta sintética.

![Dos carpetas de la tarjeta en el índice de grupos](folder-groups.png)

| Qué colocar | Qué admite el catálogo |
| --- | --- |
| `LUTS/FILE.CUB` y `LUTS/ALPHA/FILE.CUB` | Hasta 32 CUB entre raíz y un nivel de carpetas. Se prioriza la raíz. Se recorren las seis primeras carpetas válidas en orden ASCII, incluidas las vacías. |
| Nombres cortos | Hasta ocho caracteres ASCII visibles por componente antes de la extensión. Evita espacios, separadores, comodines y `=`. El firmware usa el nombre corto. Un nombre largo terminado en `.cube` puede quedar fuera. |
| `LUT01.GX3` a `LUT16.GX3` | En la raíz de la tarjeta, fuera de `LUTS`. Se ordenan por el nombre mostrado junto con las CUB de raíz. |
| Dos `Blue.cub` | `ALPHA/Blue.cub` y `ZULU/Blue.cub` pueden tener favoritos y bases de entrada diferentes. Renombrar o mover el archivo activo exige elegirlo de nuevo. |

Se omiten archivos ocultos, de sistema y carpetas más profundas. El método de lectura por bloques puede ver menos entradas si se llena su búfer. Caben 376 LUT con el paquete de 326, las dos integradas, 16 GX3 y 32 CUB. Un paquete personalizado más grande reduce el espacio para archivos de tarjeta. La caché sigue limitada a nueve conversiones CUB y se llena con el menú cerrado. Para una tabla sin caché puede ser necesario seleccionarla antes de ver la carta de color. La interfaz no abre fotografías para generar miniaturas.

### Guardado y recuperación

Para conservar los ajustes entre sesiones usa `make run` o `make run-arm`. Las tarjetas virtuales se guardan por separado en `out/card-mac/` y `out/card-arm/`. Cada una admite una sesión a la vez. El tiempo virtual avanza con las acciones. Cierra el menú y, si queda un cambio pendiente, usa **Estado del simulador → Avanzar 1,5 s**.

En una sesión temporal, abre **Pruebas de tarjeta y apagado**, activa **Tarjeta virtual no disponible** e intenta cargar otra película. El color anterior debe mantenerse. Desbloquea la tarjeta y repite. **Reiniciar** espera al guardado. **Apagar sin guardar y arrancar** permite comprobar que se recupera lo último que se escribió.

Para comprobar la **variante**, selecciona el fijo de 25 mm y abre **Ajuste fino → Variante de película** (*Fine-tune → Film variant*) en el menú simulado. Bloquea la tarjeta y pulsa **→** en esa fila. Portra 400 debe conservar su variante y la receta automática. Desbloquea la tarjeta y repite. Solo al cargar la nueva tabla pasará a selección manual. Para **Base de entrada** (*Input base*), las [pruebas automáticas](../../developer/host/test_library.py) usan un archivo `.GX3` simulado. Si se interrumpe la lectura al pasar a V-Log o al volver, se conservan la base, la película, la LUT y la configuración guardada. Si el cambio tiene éxito, V-Log sustituye temporalmente la película y la base de cámara la recupera.

Con el guardado predeterminado se verifica `NOVA.NEW` antes de actualizar `NOVA.CFG`. Al arrancar se comprueba primero `NOVA.CFG` y después la copia de recuperación. Si fallan las dos, cierra el servidor y conserva el directorio completo para revisarlo. Puedes seguir probando con `--temporary`. Evita mezclar tarjetas o ajustes reales con el laboratorio.

#### Guardado doble y vuelta al formato anterior (15)

1. Usa una tarjeta virtual temporal. Cambia un ajuste y guárdalo de la forma habitual. Activa **Herramientas → Guardado doble**. Cierra el menú y espera a que se complete la escritura. Al volver a **Herramientas**, **Ajustes de NOVA** muestra el tiempo desde el último guardado verificado de esta sesión.
2. El primer guardado crea `NVA80A.SAV` y `NVA80B.SAV`. Ambos contienen los ajustes. El siguiente cambio se escribe solo en la copia inactiva y se comprueba por relectura. El fork deja intactos `NOVA.CFG` y `NOVA.NEW` mientras la opción está activa. También respeta el `NOVA.SAV` de otras variantes.
3. Al arrancar, se valida la generación más reciente, la otra copia, CFG y NEW, en ese orden. Una recuperación por sí sola no vuelve a escribir la tarjeta. Si las dos copias fallan y queda un CFG válido, se vuelve al guardado normal. Si todos los registros reconocidos están dañados se suspende el guardado. Guarda el directorio entero antes de intervenir.
4. **Para exportar los cambios a CFG**, desactiva la opción y cierra el menú. Se comprueba CFG antes de retirar las copias, empezando por la más antigua. **Para recuperar el CFG original**, detén el simulador y aparta ambos SAV de la tarjeta virtual antes de volver a arrancar. Mientras existan copias válidas tienen prioridad sobre la edición manual de CFG.
5. Con el menú abierto, durante DISP, mientras se graba o con la tarjeta ocupada, la escritura espera. Después de un fallo, se reintenta a los dos y cuatro segundos de los respectivos fallos. Tras tres fallos para los mismos ajustes, corrige la causa y usa **Herramientas → Reintentar guardado**, o modifica un ajuste. Si cambias de tarjeta con el guardado doble activo, reinicia antes de seguir guardando.

![Tiempo desde la verificación en el simulador ARM](verified-save.png)

La cabecera de cada archivo lleva `GXS`, versión 1, número de generación y longitud de 32 bits en orden little-endian. Después del cuerpo se guarda una suma FNV-1a de 32 bits sobre la cabecera y el contenido. Un archivo de formato ajeno con un nombre reservado bloquea la escritura doble. Se conservan hasta 512 bytes de líneas `clave=valor` desconocidas fuera de los registros reservados. Si se supera el límite se suspende el guardado. Las dos copias comparten tarjeta y pueden perderse juntas si falla el soporte.

Desde `developer/`, con los dos simuladores ya compilados, puedes reproducir las [pruebas de tarjeta y S9](../../developer/host/test_card.py) y los [cortes de escritura](../../developer/host/test_saves.py). Usan directorios temporales.

```sh
python3 host/test_card.py
NOVA_TEST_ARM=1 python3 host/test_card.py
python3 host/test_saves.py
NOVA_TEST_ARM=1 python3 host/test_saves.py
```

### Tablas originales y traducción opcional

Un clon limpio usa LUT sintéticas y los menús internos en inglés. Los controles del navegador están en español. Las tablas generadas permiten comprobar las transiciones. Para valorar el color de un JPEG hace falta una prueba fotográfica.

Si ya tienes el ZIP de [NOVA 1.0.0](https://github.com/frxncyyy/nova/releases/tag/v1.0.0), ejecuta `python3 host/pack.py /ruta/al/archivo.zip`. El importador valida el paquete local de 326 tablas y escribe `out/NOVALUTS.BIN`. Tiene prioridad sobre `host/data/NOVALUTS.BIN`. Solo se cuenta la prueba del paquete original si su huella coincide con la de esa versión.

Para los menús internos en español instala las dependencias del simulador ARM y usa `python3 host/spanish.py /ruta/NotoSans-Regular.ttf /ruta/NotoSansSymbols2-Regular.ttf` con las [fuentes Noto](https://github.com/notofonts/noto-fonts/tree/ffebf8c1ee449e544955a7e813c54f9b73848eac). El resultado queda en `host/data/NOVALANG.BIN`. Parte del menú sigue en inglés. Reinicia el servidor tras cambiar los archivos.

### Comprobación del archivo de idiomas

El [lector de idiomas](../../developer/src/i18n.c) lee todo el directorio de la versión 1 y comprueba el bloque del idioma elegido antes de mostrarlo. Verifica el orden de los identificadores, las posiciones, el texto UTF-8, los terminadores y los ocho paquetes de fuentes. Cada glifo debe producir exactamente el número de píxeles declarado. Se reutiliza el espacio de memoria actual y se compila `i18n.c` optimizando el tamaño en ambos perfiles. No necesitas convertir archivos.

Si la apertura o la validación falla, NOVA usa el inglés incorporado y descarta todos los glifos adicionales. Mantiene tu preferencia de idioma. Sustituye el archivo dañado desde una copia verificada con la cámara apagada. Al volver a arrancar, o al cambiar de idioma y volver al anterior, se intenta cargar de nuevo. Así se evitan reintentos en cada fotograma. Una traducción incorrecta pero bien formada puede pasar la comprobación.

Desde `developer/` ejecuta `make CC=clang out/test-language` y `./out/test-language`. Puedes añadir la ruta de un `NOVALANG.BIN` local como argumento para revisar todos sus bloques. La [prueba sintética](../../developer/host/test_language.c) cubre los 176 puntos de corte de un archivo de prueba y errores del directorio, texto y glifos. La [prueba ARM](../../developer/host/test_language_payload.py) carga un bloque sintético de 26.100 bytes, comprueba la vuelta al inglés y la recuperación tras reponerlo. Ejecuta `python3 host/test_language_payload.py out/gx80-fw13/ram-a` y repite con `first`. Para provocar fallos usa archivos temporales en el ordenador. Estas pruebas no miden el tiempo de arranque físico ni validan otros formatos de la tarjeta.

## Correcciones y contribuciones

Las [correcciones independientes](../../GX80-LAB.md#standalone-fixes) parten de la base original. Las primeras tres cubren la lectura fallida de otra LUT, la identificación de archivos al volver a leer la tarjeta y el salto al grupo anterior. Para comprobar las siguientes, ejecuta la prueba desde `developer/` en la rama indicada. Las pruebas usan datos sintéticos. Los programas Python que compilan el simulador sustituyen las barreras ARM y los periféricos en una copia temporal.

| Rama | Qué comprobar | Prueba |
| --- | --- | --- |
| [fix/disp-drag](https://github.com/lpla/nova/tree/fix/disp-drag) | En upstream el arrastre vertical cerraba DISP. La corrección mantiene abierta la vista y conserva el toque y el gesto horizontal. La navegación vertical por grupos es propia del laboratorio. | `python3 host/test_disp_drag.py` |
| [fix/lut-base](https://github.com/lpla/nova/tree/fix/lut-base) | Si se interrumpe la lectura al cambiar de base en cualquier dirección, se conservan película, LUT y base. | `python3 host/test_lut_base.py` |
| [fix/film-variant](https://github.com/lpla/nova/tree/fix/film-variant) | Los datos incompletos, las muestras inválidas y una variante que apunta a la tabla original dejan intacto el color. Se puede reintentar. | `python3 host/test_film_variant.py` |
| [fix/cube-validation](https://github.com/lpla/nova/tree/fix/cube-validation) | Rechazo de dominios, tamaños y muestras inválidas y conversión de crominancia negativa. | `cc -std=c11 -DCUBE_HOST -fsanitize=address,undefined -fno-sanitize-recover=all host/test_cube.c -o /tmp/nova-cube && /tmp/nova-cube` |
| [fix/gx3-validation](https://github.com/lpla/nova/tree/fix/gx3-validation) | Revalidación de versión, longitud y rango al leer. | `python3 host/test_gx3.py` |
| [fix/menu-utf8](https://github.com/lpla/nova/tree/fix/menu-utf8) | Cortes y líneas en caracteres completos, incluso con entradas truncadas. | `cc -std=c11 -fsanitize=address,undefined host/test_utf8.c -o /tmp/nova-utf8 && /tmp/nova-utf8` |
| [fix/config-retries](https://github.com/lpla/nova/tree/fix/config-retries) | Una copia NEW verificada se conserva si falla CFG. Se limitan los reintentos. | `python3 host/test_config_retries.py` |
| [fix/pool-release](https://github.com/lpla/nova/tree/fix/pool-release) | Mantiene pendiente la reserva cuando falla la devolución. La prueba simula el fallo en la política normal. | `python3 host/test_pool_release.py` |
| [fix/webcam-encoder-restart](https://github.com/lpla/nova/tree/fix/webcam-encoder-restart) | Respeta la pausa de recuperación y ordena un solo reinicio. Prueba respuesta tardía y paradas imprevistas con LLVM, LLD y Unicorn. | `python3 test/video/test_encoder_restart.py` |
| [fix/grain-status](https://github.com/lpla/nova/tree/fix/grain-status) | Cambiar el nivel o tipo de grano no repite mensajes anteriores. Se prueban los dos estados del límite de vídeo, los avisos de error y un reintento. | `python3 test/grain/test_grain_status.py` |
| [fix/about-firmware](https://github.com/lpla/nova/tree/fix/about-firmware) | Acerca de indica el destino de compilación o el simulador. | `python3 host/test_about.py` |
| [fix/lang-block](https://github.com/lpla/nova/tree/fix/lang-block) | Volver al inglés sin conservar glifos de una carga fallida. | `cc -std=c11 -fsanitize=address,undefined host/test_language.c -o /tmp/nova-language && /tmp/nova-language` |
| [fix/lumix-mono](https://github.com/lpla/nova/tree/fix/lumix-mono) | Comprobar las [dos curvas monocromas](shooting.es.md#monocromo-de-lumix) de 0 a 100 y poner y quitar un virado. | `python3 host/test_lumix_mono.py` |

Si combinas las ramas antiguas de relectura y base con la de validación GX3, pon un 1 en el byte de versión de sus datos de prueba. En el laboratorio ya se usa la versión correcta.

El [registro de propuestas](../../GX80-LAB.md#what-goes-into-this-fork) enlaza las incidencias, aportaciones de otros forks y pruebas pendientes.

La [prueba opcional del navegador](../../developer/host/test_ui.py) usa una tarjeta temporal. Instala `playwright` en el entorno virtual del simulador y ejecuta `python3 host/test_ui.py --chromium "/ruta/al/ejecutable/de/Chrome"`. Repite con `--arm`. Comprueba los atajos G y C, el botón de comparación, el gesto que comienza en SET, la cancelación y la vista de 390 píxeles de ancho. La integración continua prueba el servidor HTTP por separado.

Antes de proponer un cambio, anota el caso mínimo, el resultado esperado y el observado. Incluye sistema, arquitectura, commit, versiones y pruebas ejecutadas. Para cambios de cámara, añade los márgenes de memoria y los dos informes de compilación. Separa los resultados de escritorio, ARM, enlace 1.3 y cámara. Quita rutas personales, números de serie y datos de usuario. Conserva en local los volcados, los archivos de la SD y los binarios.
