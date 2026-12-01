# DuckyLab — Documentación educativa de DuckyScript

**Audiencia:** personas que empiezan desde cero. Esta es la versión en Markdown de la documentación integrada en el IDE (pestaña *Documentación*), ampliada para estudio offline. Los ejercicios están diseñados para ejecutarse en el **escritorio simulado** de DuckyLab: inocuos, sin contacto con equipos reales.

> ⚠️ **Ética y legalidad.** BadUSB es una técnica de ataque real. Este material es para entender cómo funciona y defenderse de ello. Ejecutar payloads en equipos ajenos sin autorización escrita es ilegal en la mayoría de jurisdicciones. Practica siempre en tu laboratorio (DuckyLab) o en equipos que te pertenezcan.

## 1. ¿Qué es BadUSB?

Un dispositivo USB se presenta ante el sistema como uno o varios tipos de aparato: memoria, teclado, ratón, adaptador de red… El ataque BadUSB explota esa confianza: un dispositivo controlado por un atacante se hace pasar por **teclado** y escribe pulsaciones que el sistema operativo no puede distinguir de las de una persona. No hay diálogo de permisos ni antivirus que bloquee «teclear».

El USB Rubber Ducky de Hak5 es hardware diseñado específicamente para eso: se conecta, espera unos segundos (para que el sistema reconozca el dispositivo) y ejecuta un payload DuckyScript guardado en su tarjeta MicroSD.

DuckyLab existe para **estudiar ese mecanismo sin riesgo**: los payloads solo actúan sobre un escritorio simulado o sobre máquinas virtuales aisladas y desechables.

## 2. ¿Qué es DuckyScript?

Es el lenguaje de macros de los dispositivos Hak5. La versión original (1.0, 2010) tenía dos acciones: inyectar teclas y esperar. La actual (**3.0**, 2022) es un lenguaje estructurado con variables, condicionales, bucles y funciones, y mantiene **compatibilidad**: un payload 1.0 es válido en 3.0. DuckyLab implementa un motor propio del lenguaje (lexer → parser → AST → intérprete) siguiendo la referencia pública oficial; la matriz de comandos con su estado real de implementación está en `docs/04-duckyscript-soporte.md`.

## 3. ¿Cómo funciona la inyección de teclado?

Un teclado USB no envía letras: envía **scancodes** (códigos de tecla *física*) y un byte de **modificadores** (Shift, Ctrl, Alt, Win). El sistema convierte scancode+distribución en caracteres con su tabla de teclado. Consecuencias:

- **Carácter ≠ tecla.** «@» es Shift+2 en EN-US pero AltGr+2 en ES-ES. «ñ» no existe físicamente en EN-US.
- **La distribución del huésped decide.** Si el payload mapea con ES-ES y el sistema tiene EN-US, el texto sale corrupto (escribirías «;» queriendo «ñ»). Es el fallo clásico de BadUSB real y en DuckyLab puedes reproducirlo cambiando el perfil de teclado.
- **Teclas muertas.** «á» en español = tecla muerta ´ y luego «a»; el huésped compone el glifo. DuckyLab inyecta la secuencia física real.

## 4. Diferencias entre DuckyScript 1.0 y 3.0

| Aspecto | 1.0 | 3.0 |
|---|---|---|
| Instrucciones | STRING, DELAY, teclas, combos | todas + estructura completa |
| Control de flujo | solo REPEAT n | IF/ELSE IF/ELSE, WHILE, FUNCTION, RETURN |
| Variables | no | VAR $X (enteros 0–65535), operadores |
| Aleatoriedad | no | RANDOM_*, $_RANDOM_INT, jitter |
| Bloques de texto | no | STRING/STRINGLN … END_STRING(LN) |
| Compatibilidad | — | los payloads 1.0 corren sin cambios |

## 5. Sintaxis

Una instrucción por línea; los comandos no distinguen mayúsculas. Comentarios con `REM` (línea) o `REM_BLOCK … END_REM` (bloque). Constantes de compilación con `DEFINE #NOMBRE valor` (sustitución textual al parsear):

```
REM comentario de una línea
REM_BLOCK
  comentario de varias líneas
END_REM
DEFINE #MENSAJE Hola clase
STRING #MENSAJE
```

Los argumentos de STRING/STRINGLN son **literales**: no se interpretan variables dentro del texto.

## 6. Comandos

- **Texto:** `STRING texto` (escribe), `STRINGLN texto` (escribe + ENTER), bloque `STRING … END_STRING` (colapsa líneas en una), bloque `STRINGLN … END_STRINGLN` (here-doc: conserva saltos, quita la primera tabulación).
- **Teclas:** `ENTER SPACE TAB ESC BACKSPACE DELETE`, cursores `UP DOWN LEFT RIGHT` (alias `UPARROW`…), `PAGEUP PAGEDOWN HOME END INSERT PRINTSCREEN MENU PAUSE`, `F1…F12`.
- **Combos:** modificadores encadenados + tecla: `CTRL s`, `GUI r`, `CTRL ALT DELETE`.
- **Especiales:** `HOLD k` / `RELEASE k` (mantener), `INJECT_MOD m` (modificador solo), `DELAY n`, `RESET` (vacía el búfer), `STOP_PAYLOAD`, `RESTART_PAYLOAD`, `REPEAT n` (legado 1.0: repite la instrucción de inyección anterior).

Cada instrucción, con sintaxis, ejemplo y estado de implementación, está en el autocompletado y en el tooltip del editor.

## 7. Modificadores

`CTRL`/`CONTROL`, `SHIFT`, `ALT`, `GUI`/`WINDOWS`, `COMMAND` (macOS, equivalente a GUI), `OPTION` (macOS, equivalente a ALT). El combo mantiene los modificadores, pulsa la tecla y suelta todo. `INJECT_MOD GUI` pulsa y suelta el modificador sin tecla adicional. Con `HOLD SHIFT … RELEASE SHIFT` los STRING intermedios salen en mayúsculas — en el escritorio simulado verás la composición, igual que con un teclado físico.

## 8. Delays

`DELAY n` espera n milisegundos (mínimo oficial **20**; valores menores generan advertencia). Sirven para que el huésped reaccione: abrir un menú, lanzar una app. Un delay demasiado corto es la causa nº1 de payloads «que fallan a veces». En DuckyLab el control **Velocidad** escala los delays del simulador (hasta 100×) y la pestaña Timeline muestra el tiempo real consumido por instrucción.

## 9. Variables y estructuras de control

```
VAR $I = 0
VAR $MAX = 5
WHILE ( $I < $MAX )
  STRINGLN paso
  $I = ( $I + 1 )
END_WHILE
IF ( $I == $MAX ) THEN
  STRINGLN terminado
ELSE IF ( $I == 0 ) THEN
  STRINGLN nada
ELSE
  STRINGLN raro
END_IF
```

Variables enteras sin signo **0–65535** (con envolvimiento) o booleanos TRUE/FALSE. Operadores: `+ - * / % ^` (aritmética), `== != < > <= >=` (comparación), `&& ||` (lógicos, cortocircuito), `& | << >>` (bit a bit). La guía oficial recomienda (y en DuckyLab se admite) el uso de paréntesis para fijar precedencia. Internas: `$_RANDOM_INT` (entero aleatorio entre `$_RANDOM_MIN` y `$_RANDOM_MAX`), `$_OS` (sistema objetivo del entorno), `$_JITTER_ENABLED`/`$_JITTER_MAX` (aleatorización del timing).

Guardia de laboratorio: un WHILE sin salida se corta a las 100.000 iteraciones (protección del entorno, no regla del lenguaje).

## 10. Funciones

```
FUNCTION SALUDA()
  STRINGLN hola desde la función
END_FUNCTION

SALUDA()
```

Se definen con `FUNCTION nombre() … END_FUNCTION` y se llaman como `nombre()`. `RETURN` termina devolviendo un entero o booleano. Las variables son globales. DuckyLab permite llamadas adelantadas (llamar antes de definir), como en la compilación oficial.

## 11. Perfiles de teclado

DuckyLab incluye EN-US, ES-ES y ES-419 derivadas de xkeyboard-config (freedesktop.org). Ejemplos de diferencias reales:

| Carácter | EN-US | ES-ES | ES-419 |
|---|---|---|---|
| @ | Shift+2 | AltGr+2 | AltGr+2 |
| ñ | no existe | tecla ñ | tecla ñ |
| # | Shift+3 | AltGr+3 | **Shift+3** |
| ~ | Shift+` | **AltGr+4** | **AltGr+ñ** |
| á | no existe | muerta ´ + a | muerta ´ + a |

El apóstrofo ASCII `'` no existe en ES-ES (su tecla produce la tilde muerta): el motor lo reporta como no mapeable en vez de fingir un resultado. Esta distinción — carácter lógico, tecla física y distribución — es el núcleo de la fidelidad de DuckyLab.

## 12. Debugging

El debugger opera sobre el mismo motor que ejecuta el payload:

- **Breakpoints:** clic en el número de línea del editor. La pausa es *antes* de la línea marcada.
- **Paso a paso:** `⤵ Paso` (una instrucción), `⏭ Sobre` (no entra en funciones), `⏵ Seguir`, `⏸ Pausar`, `■ Detener`.
- **Paneles:** variables y contexto en vivo, errores con línea/columna/código, Timeline (cada instrucción con su tiempo), registro de Teclas (carácter → pulsaciones físicas), estado del entorno.
- **Sincronía con el entorno:** con backend, mientras el payload está pausado puedes observar la pantalla de la VM antes de continuar.

## 13. Ejecución

El selector **Destino** decide dónde corre el payload:

1. **Escritorio simulado** (Windows/Linux SIMULADO): disponible siempre, incluso sin backend. No es una VM: reproduce el efecto del teclado (foco, combos, Bloq Mayús, teclas muertas). Es el entorno de aprendizaje.
2. **QEMU/KVM:** con un backend desplegado en host con virtualización, el payload se inyecta por QMP en VMs reales y aisladas. Sin KVM, el proveedor aparece NO DISPONIBLE con el motivo exacto: nunca se finge una ejecución.
3. **macOS:** solo sobre hardware Apple (licencia); integración preparada como extensión P2. No se simula.

Los payloads nunca interactúan con tu equipo real: no existe canal desde el payload hacia el host.

## 14. Errores comunes

| Código | Causa | Solución |
|---|---|---|
| DUCKY-S002 | comando no reconocido | revisa el nombre (hay sugerencia «¿quiso decir…?») |
| DUCKY-S010 | bloque sin cerrar | falta END_IF/END_WHILE/END_STRING(LN) |
| DUCKY-S004 | IF/WHILE sin paréntesis | `IF ( condición ) THEN` |
| DUCKY-S006 | REPEAT sin objetivo | REPEAT va tras STRING/STRINGLN/combo/DELAY |
| DUCKY-R001 | variable no declarada | declara con `VAR $X = …` |
| DUCKY-R005/006 | guardias (RESTART/WHILE) | revisa la condición de salida |
| DUCKY-W002 | carácter no mapeable | cambia el perfil de teclado o el texto |
| DUCKY-W003 | DELAY < 20 ms | usa el mínimo oficial |
| DUCKY-W004 | comando de dispositivo | ATTACKMODE etc. no hacen nada virtual |

## 15. Pruebas en entornos virtualizados

Flujo recomendado: **1)** validar sintaxis → **2)** ejecutar en simulador a velocidad 100× → **3)** depurar con breakpoints → **4)** probar los tres perfiles de teclado → **5)** con backend+KVM: snapshot inicial, ejecutar en la VM real, revisar timeline, restaurar snapshot → **6)** guardar versión (Ctrl+S) y consultar el historial. El historial registra payload, versión del lenguaje, sistema objetivo, perfil de teclado, fecha, duración, resultado y errores.

## Ejercicios progresivos (todos inocuos)

1. **Hola mundo:** `STRINGLN Hola laboratorio` en el simulador.
2. **Atajo:** `GUI r` + `STRINGLN notepad` + `ENTER` abre el editor simulado.
3. **Modificadores:** `HOLD SHIFT` + `STRING abc` + `RELEASE SHIFT` → «ABC».
4. **Delays:** baja el delay de la plantilla 01 a 50 ms y observa qué falla.
5. **Variables:** contador del 1 al 5 con WHILE.
6. **Funciones:** convierte el contador en función `CUENTA()`.
7. **Teclado:** `STRING ñ@~á` con los tres perfiles; explica cada diferencia.
8. **Aleatorio:** genera 4 caracteres con RANDOM_* (no funcionan como contraseña: son demostración).
9. **Errores:** pega el bloque del §14 con errores y corrígelos uno a uno.
10. **Debugging:** plantilla 08 con breakpoint en la línea 3, paso a paso completo.
11. **Snapshots (backend):** snapshot → ejecutar → restaurar → verificar el estado.
12. **Compatibilidad:** escribe un payload estilo 1.0 (solo REM/DELAY/STRING/GUI/ENTER/REPEAT) y verifica que corre idéntico.

## Biblioteca de payloads educativos

Incluida en el IDE (pestaña *Plantillas*): hola mundo, atajos y modificadores, delays y jitter, variables y bucles, funciones, diferencias de teclado, aleatorio, depuración. Todos escriben texto en el escritorio simulado; ninguno toca red, archivos ni procesos.
