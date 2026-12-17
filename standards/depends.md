# 📦 Jarjarbin06 — DEPENDS Specification

> Declares which other Jarjarbin06 repositories, or which of their components, a repository uses.

---

## 🔹 1. Core Principle

A repository MAY define a file named:

```
DEPENDS
```

It lists the **internal** dependencies of the repository: other repositories of the Jarjarbin06 ecosystem (personal repositories, Jarjarbin-Studio and the other owners listed in the profile configuration).

External dependencies (pygame, uvicorn, the C standard library...) stay in the build files (`pyproject.toml`, `requirements.txt`, `Makefile`) and are never listed here.

The profile README draws the ecosystem map from these files.

---

## 🔹 2. File Rules

### Content format:

* One dependency per line
* `<repo>`: the whole repository
* `<repo>:<component>`: one component of a kit, named as in its `BADGES` file (`project-<name>`)
* Blank lines are ignored
* Lines starting with `#` are comments

### Short form for kits with a kit line

When the components of a kit are named `<Kit>:<Tool>` (see the BADGES specification), the tool name alone is enough:

```
jarbin-toolkit:Console
```

is read as `jarbin-toolkit:Jarbin-ToolKit:Console`.

Rules:

* Repository names are matched without case sensitivity
* A dependency is listed once
* A repository never depends on itself
* Must be deterministic and machine-readable

---

## 🔹 3. Examples

### Python tool using two tools of jarbin-toolkit

```
jarbin-toolkit:Error
jarbin-toolkit:Log
```

### C project using one library of Epitech_Base

```
Epitech_Base:LibStr
```

### Game using a whole engine

```
JarEngine
```

---

## 🔹 4. Profile Behavior

* A dependency on a repository hidden from the profile (no `STATUS` or `VERSION`) is drawn greyed out
* An unknown repository or component is drawn greyed out and reported by the profile lint
* A dependency cycle is reported by the profile lint
* Without any `DEPENDS` file, the ecosystem map is not shown

---

## 🔹 5. Separation Rule

| File    | Purpose                    |
| ------- | -------------------------- |
| STATUS  | lifecycle state            |
| VERSION | release identity           |
| BADGES  | structural classification  |
| DEPENDS | internal dependency graph  |
