# Tutorial: primeros días en la terminal

Hacelo en orden, con un proyecto que conozcas. Cada parte lleva unos 10 minutos. La referencia completa está en [`TERMINAL.md`](TERMINAL.md).

**Si te perdés:** `Esc` varias veces y `:qa!` cierra Neovim sin guardar.

## 1. Moverte entre repos

```bash
z borealis_backend   # saltar a una carpeta por su nombre
z saas bill          # alcanza con partes del nombre
zi                   # elegirla de una lista
```

`z` conoce tus repos de `~/Documentos/code` y aprende las carpetas que vas visitando.

| Tecla | Qué hace en la consola |
|---|---|
| `Ctrl+R` | Buscar un comando que ya usaste |
| `Ctrl+T` | Buscar un archivo y pegar su ruta |

**Practicá:** entrá a tres repos distintos solo con `z`.

## 2. Abrir un proyecto

```bash
rh-dev
```

Escribí parte del nombre y Enter. Se abren tres ventanas: editor, servidor y git.

Si ves la barra `1 editor  2 servidor  3 git` arriba, ya estás adentro. Si cerraste Neovim, `rh-dev .` lo vuelve a abrir.

`Ctrl+a` se aprieta, **se suelta**, y después va la otra tecla:

| Tecla | Qué hace |
|---|---|
| `Ctrl+a` `2` | Ir a la ventana 2 (servidor) |
| `Ctrl+a` `f` | **Saltar a otro proyecto**; el actual sigue abierto |
| `Ctrl+a` `s` | Ver los proyectos abiertos |
| `Ctrl+a` `q` | Salir sin cerrar nada |

**Practicá:** abrí un backend y un frontend, levantá los dos servidores y saltá de uno a otro.

## 3. Leer código, sin editar

| Tecla | Qué hace |
|---|---|
| `Espacio Espacio` | Buscar un archivo |
| `Espacio /` | Buscar texto en el proyecto |
| `Espacio e` | Árbol de archivos |
| `h` `j` `k` `l` o flechas | Mover el cursor |
| `gd` | Ir a la definición |
| `Ctrl+o` | Volver |
| `gr` | Ver dónde se usa |
| `K` | Ver el tipo y la documentación |

**Practicá:** desde un controller, llegá con `gd` hasta el repositorio y volvé con `Ctrl+o`.

## 4. Editar

| Tecla | Qué hace |
|---|---|
| `i` | Empezar a escribir |
| `Esc` | Dejar de escribir |
| `u` / `Ctrl+r` | Deshacer / rehacer |
| `dd` / `yy` / `p` | Cortar / copiar una línea / pegar |
| `ciw` | Cambiar la palabra bajo el cursor |
| `Espacio c r` | Renombrar en todo el proyecto |
| `Espacio c a` | Correcciones rápidas, como agregar un import |
| `:w` / `:q` | Guardar / salir |

**Practicá:** renombrá una variable, mirá el cambio en la ventana 3 y deshacelo.

## 5. Tests y git

| Tecla | Qué hace |
|---|---|
| `Espacio t r` | Correr el test donde está el cursor |
| `Espacio t t` | Correr todos los del archivo |
| `Espacio t s` | Ver los resultados (Jest) |

En la ventana 3 (lazygit): `espacio` agrega el archivo, `c` hace el commit, `P` lo sube, `p` trae cambios y `?` muestra la ayuda.

## 6. Saltar entre tus archivos de siempre

Parado en un archivo, `Espacio H` lo marca. `Espacio h` muestra los marcados y `Espacio 1`, `Espacio 2`... van directo.

**Practicá:** marcá el controller, el service y el test de lo que estés haciendo.

## Después

Para que los movimientos salgan solos, corré `gentleman-dots` y entrá **solo** a *Vim Mastery Trainer*. No instales nada desde ahí.
