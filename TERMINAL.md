# Trabajar desde la terminal

**¿Primera vez? Empezar por [`TUTORIAL.md`](TUTORIAL.md).**

Neovim y tmux para NestJS, Angular y Java, con la base de [Gentleman.Dots](https://github.com/Gentleman-Programming/Gentleman.Dots). HyDE sigue a cargo de kitty y zsh.

> **En otra PC:** este repo trae solo la guía. La configuración de Neovim y tmux y el comando `rh-dev` no están versionados acá; hay que copiarlos de la PC original.

**No correr el instalador `gentleman-dots`.** Reemplaza `kitty.conf`, cambia la consola predeterminada y actualiza todo el sistema. El programa sirve para el entrenador de Vim (*Vim Mastery Trainer*).

## Empezar

```bash
rh-dev            # elegir un proyecto de ~/Documentos/code
rh-dev <carpeta>  # abrir uno puntual
```

Abre tres ventanas: **1 editor** (Neovim), **2 servidor** (consola libre) y **3 git** (lazygit). Si el proyecto ya estaba abierto, vuelve a él.

## tmux

`Ctrl+a`, soltar, y después la tecla:

| Tecla | Acción |
|---|---|
| `1` `2` `3` | Ir a la ventana |
| `v` / `d` | Dividir al costado / abajo |
| `c` | Ventana nueva |
| `q` | Salir sin cerrar nada. `rh-dev` vuelve a entrar |
| `f` | Saltar a otro proyecto |
| `s` | Lista de proyectos abiertos |
| `z` | Agrandar el panel, y volver |
| `Espacio` | Menú con todas las opciones |
| `Ctrl+s` / `Ctrl+r` | Guardar / recuperar las sesiones, para después de reiniciar |

Sin `Ctrl+a`: `Alt+g` abre una consola flotante. El mouse funciona.

## Neovim

`Espacio` es la tecla principal: al apretarla aparece un menú con lo que sigue. `i` para escribir, `Esc` para dejar de escribir, `:w` guardar, `:q` salir.

| WebStorm | Neovim |
|---|---|
| Buscar archivo | `Espacio Espacio` |
| Buscar texto en el proyecto | `Espacio /` |
| Árbol de archivos | `Espacio e` |
| Ir a la definición / volver | `gd` / `Ctrl+o` |
| Ver usos | `gr` |
| Ver tipo o documentación | `K` |
| Renombrar símbolo / archivo | `Espacio c r` / `Espacio c R` |
| Correcciones rápidas | `Espacio c a` |
| Ordenar imports | `Espacio c o` |
| Lista de errores | `Espacio x x` |
| Correr el test actual / el archivo | `Espacio t r` / `Espacio t t` |
| Punto de interrupción | `Espacio d b` |
| Claude Code | `Espacio a c` |

Al guardar, formatea con Prettier si el proyecto lo tiene configurado.

**Depurar NestJS:** correr `npm run start:debug` en la ventana 2, poner el punto con `Espacio d b`, apretar `Espacio d c` y elegir "NestJS: conectar al puerto 9229".

## Java y Spring Boot

Funciona con Maven y Gradle, incluido Lombok. Cada proyecto usa el JDK de SDKMAN que pide su configuración. Al abrir un archivo tarda unos segundos en estar listo.

- **No formatea al guardar**, para no pelear con el estilo de IntelliJ. A mano: `Espacio c f`.
- **Tests:** `Espacio t r` y `Espacio t t`. Los que dependen de opciones del `pom.xml` (como `argLine`) hay que correrlos con `mvn test`.
- **Depurar Spring Boot:** correr `mvn spring-boot:run -Dspring-boot.run.jvmArguments="-agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=5005"`, apretar `Espacio d c` y elegir "Debug (Attach) - Remote".
- **Servidor de Java (jdtls):** está en `~/.local/share/jdtls`, fuera de Mason, que apunta a versiones ya borradas. Se actualiza bajando la nueva y cambiando el enlace `current`.

## Archivos

| Archivo | Qué es |
|---|---|
| `~/.config/nvim/` | Base de Gentleman.Dots |
| `~/.config/nvim/lua/plugins/rh-*.lua`, `plugin/rh-opciones.lua` | Lo propio |
| `~/.config/nvim/lazyvim.json` | Lenguajes activados. Se cambian con `:LazyExtras` |
| `~/.config/tmux/tmux.conf` | Base de Gentleman.Dots |
| `~/.config/tmux/rh.conf` | Lo propio |
| `~/.local/bin/rh-dev` | Abre los proyectos |

HyDE no toca ninguno. Neovim se actualiza con pacman, y los plugins con `:Lazy update`, seguido de `:TSUpdate`. Antes de actualizar, copiar `~/.config/nvim/lazy-lock.json`: si algo sale mal, se restaura esa copia y se corre `:Lazy restore`.
