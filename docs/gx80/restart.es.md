# Reinicio sin retirar la batería · GX80 1.3

[English](restart.md) · [Guía del fork](README.es.md) · [Pruebas de pantalla](finder.es.md)

Al apagar y encender la GX80 con la batería puesta, parte de la memoria puede conservar su contenido. NOVA guarda los bytes originales de sus cambios temporales en un diario. En la siguiente carga intenta deshacerlos si siguen teniendo el valor que escribió NOVA. Hay dos fallos independientes. El fork integra las propuestas de Andrea Faggin en commits separados.

## Cambios de película

[PR #46](https://github.com/frxncyyy/nova/pull/46) · [Integración](https://github.com/lpla/nova/commit/954c256f1d687a58d558ee0cdda1d596f602f742)

El diario agrupa escrituras contiguas de hasta ocho bytes. Antes, actualizar un byte ya agrupado volvía a consumir espacio. Ahora una escritura contenida en la última entrada que se solapa actualiza solo los bytes de NOVA y conserva los originales. Un solapamiento parcial crea otra entrada y se deshace primero. El límite sigue en 926 entradas, con 48 reservadas y 878 para datos.

Con Classic Chrome al 80 %, Portra 400 al 60 % y Vivid al 100 %, el programa anterior pasó por 337, 769 y 878 entradas en ARM. Omitió 1.891 registros y quedaron 257 bytes distintos en las tablas de color tras deshacer los cambios. Terminar en Classic Chrome también agotaba el diario, aunque el resultado final ocultaba el fallo. Con la corrección, doce aplicaciones seguidas se mantuvieron en 289 entradas, sin omisiones. Los descriptores y las tablas volvieron a coincidir byte a byte. El ensayo en C aislado solo escribe cinco bloques de color y se mantiene en 199 entradas tras seis pasadas.

## Recuperación de ajustes de Panasonic

[PR #49](https://github.com/frxncyyy/nova/pull/49) · [Integración](https://github.com/lpla/nova/commit/1331842c25923ffa617a0e76efe563ae02564987)

Los archivos `NOVACS01.BIN` a `NOVACS10.BIN` contienen ajustes de la cámara. `NOVA.CFG` guarda las preferencias de NOVA. Antes, recuperar el estilo 1 sobre el 2 añadía 88 entradas al diario y, en la carga siguiente, volvía el 2. Ahora la restauración validada y su reversión en caso de error se ejecutan sin añadir entradas. Se conserva el 1 y, si el usuario elige después el 3, se conserva el 3. El cambio mantiene las comprobaciones del archivo y del estado de la cámara, la opción de incluir memorias personalizadas y la política de recarga al arrancar.

## Cómo repetirlo

Desde `developer/`, tras [compilar los dos perfiles](README.es.md#compilar-para-firmware-13), usa los nombres del flujo de integración o sustitúyelos por los tuyos.

```sh
sh test/boot/journal_check.sh
for profile in first ram-a; do
  python3 host/test_restart_payload.py "out/gx80-fw13/$profile"
done
```

| Imagen ARM | Diario | Ajustes | Total |
| --- | ---: | ---: | ---: |
| [Anterior](https://github.com/lpla/nova/commit/8fa065f530283a9d64a724847e385b4f104cdf12) | 2/6 | 3/7 | 5/13 |
| Solo #46 | 6/6 | 3/7 | 9/13 |
| Solo #49 | 2/6 | 7/7 | 9/13 |
| Ambas, normal y diagnóstico por separado | 6/6 | 7/7 | 13/13 |

[Unicorn](../../developer/host/test_restart_payload.py) ejecuta las funciones ARM enlazadas de NOVA. La memoria, el reloj, las curvas de entrada, el almacenamiento y las respuestas de Panasonic son simulados. Las pruebas incluyen tarea aún activa, límite del diario, cambios externos, archivo alterado, modo personalizado, inclusión opcional de seis bloques de memorias y reversión al fallar la segunda validación. La prueba de arranque comprueba cuándo se solicita una recarga. El emulador ejecuta aparte la operación de restauración.

## Prueba en una GX80

Con el [diagnóstico de reinicio](https://github.com/lpla/nova/commit/1331842c25923ffa617a0e76efe563ae02564987), la cámara arrancó, tomó la primera RAW+JPEG antes de abrir NOVA y permitió ampliarla. Se conservaron Classic Chrome al 80 %, LUT y grano apagados. La lectura inicial mostró cero omisiones y ningún intento de recarga automática. Hubo un guardado. Sigue pendiente demostrar la restauración de #49 en la cámara. Esta versión precede a la [corrección del reloj al cerrar](finder.es.md).

## Protocolo de comprobación

1. Con una copia verificada y la GX80 en P o A, anotar el color inicial, sin LUT ni grano. Comprobar el primer JPEG antes de abrir NOVA y leer los contadores iniciales del diario si están disponibles.
2. Probar los tres colores en el mismo orden y repetir. Comparar el número de entradas y las omisiones. El equipo real también registra otras operaciones. La cifra de 289 solo corresponde al ensayo. Volver al color inicial. Cambiar de película puede reordenar Recientes.
3. Cerrar NOVA, esperar al fin de las escrituras y apagar con el interruptor. Encender con la misma batería, comprobar el primer JPEG y los controles antes de abrir NOVA. Detenerse ante cualquier aviso o pérdida de respuesta.
4. Para #49, anotar primero el estado de **Auto save + reload** sin modificarlo. Una recarga solo se solicita si la copia es válida y difiere del estado actual. Un arranque sin recarga deja la restauración pendiente de comprobar. Reservar la prueba con cambios de ajustes para una copia de ensayo y conservar las memorias C del usuario.

El [informe de apagado y consumo en reposo #13](https://github.com/frxncyyy/nova/issues/13) requiere medición independiente en la cámara. Estas pruebas no miden el consumo ni demuestran que la cámara se apague por completo.
