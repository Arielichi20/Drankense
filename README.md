# 🤖 Drankense Bot

Un bot de Discord desarrollado para gestionar servidores y proporcionar funcionalidades útiles.

## 📋 Características

- **Gestión de listas**: Banlist y cheaterlist
- **Resultados**: Sistema de resultados personalizados
- **Moderación**: Comandos de reinicio y administración
- **Demostración**: Comandos de prueba y demostración

## 🚀 Instalación

1. **Clona el repositorio**:
   ```bash
   git clone https://github.com/Arielichi20/Drankense.git
   cd Drankense
   ```

2. **Instala las dependencias**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configura el bot**:
   - Copia `.env.example` a `.env`
   - Añade tu token de Discord y otras configuraciones

4. **Ejecuta el bot**:
   ```bash
   python src/main.py
   ```

## 📁 Estructura del Proyecto

```
Drankense/
├── src/
│   ├── main.py          # Archivo principal del bot
│   └── cogs/            # Comandos organizados por categorías
│       ├── banlist.py   # Gestión de lista de baneados
│       ├── cheaterlist.py # Gestión de lista de tramposos
│       ├── demostracion.py # Comandos de demostración
│       ├── reboot.py    # Comandos de reinicio
│       └── results.py   # Sistema de resultados
├── config/
│   └── secrets.py       # Configuración de tokens y secretos
├── docs/                # Documentación
├── utils/               # Utilidades auxiliares
├── assets/              # Recursos (imágenes, etc.)
├── requirements.txt     # Dependencias de Python
└── .env                 # Variables de entorno (no incluido en git)
```

## ⚙️ Configuración

### Variables de Entorno (.env)

```env
TOKEN=tu_token_de_discord_aqui
VISION_ID=id_del_canal_de_vision
```

## 🔧 Comandos Disponibles

| Comando | Descripción |
|---------|-------------|
| `>banlist` | Gestiona la lista de usuarios baneados |
| `>cheaterlist` | Gestiona la lista de usuarios tramposos |
| `>results` | Muestra resultados personalizados |
| `>reboot` | Reinicia el bot (solo administradores) |

## 🤝 Contribuir

1. Fork el proyecto
2. Crea una rama para tu feature (`git checkout -b feature/AmazingFeature`)
3. Commit tus cambios (`git commit -m 'Add some AmazingFeature'`)
4. Push a la rama (`git push origin feature/AmazingFeature`)
5. Abre un Pull Request

## 📝 Licencia

Este proyecto está bajo la Licencia MIT. Consulta el archivo `LICENSE` para más detalles.

## 👥 Autor

- **Arielichi20** - [Perfil de GitHub](https://github.com/Arielichi20)

## 🆘 Soporte

Si tienes algún problema o sugerencia, por favor abre un [issue](https://github.com/Arielichi20/Drankense/issues) en GitHub.