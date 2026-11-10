# TecniControl 🛠️

App para empresas de mantenimiento de **aires acondicionados y lavadoras**: clientes, agenda de
trabajos, recordatorios a los 6 meses, inventario, gastos, cierre de caja y reportes.
Funciona en celular, tablet o computadora, directamente en el navegador, y se puede instalar como app.

Con GitHub Pages activo queda en: `https://TU-USUARIO.github.io/empanadictos/mantenimiento/`

## Primer uso

1. Abra el enlace y cree la cuenta del **administrador** (nombre del negocio, su nombre y una clave de 6 o más caracteres).
2. Marque *Cargar datos de ejemplo* si quiere probarla con información ficticia (luego se borra en Ajustes).
3. En **Ajustes → Usuarios** cree un usuario por cada técnico.

## Qué hace

| Sección | Para qué sirve |
|---|---|
| **Inicio** | Trabajos de hoy, clientes por avisar, stock bajo e ingresos del día |
| **Agenda** | Agendar trabajos (cliente, equipos, fecha, hora, técnico), completarlos, cancelarlos; carga de los próximos 7 días; pendientes de cobro |
| **Clientes** | Ficha con teléfono, dirección, equipos, historial y botones de Llamar / WhatsApp / SMS |
| **Avisos** | Lista de clientes a los que ya les toca mantenimiento (por defecto a los 6 meses), con el mensaje listo para enviar |
| **Inventario** | Repuestos y equipos para la venta, mínimos, entradas y ventas |
| **Caja** | Ingresos automáticos, gastos operativos y cierre de caja diario con diferencia (sobrante / faltante) |
| **Reportes** | Trabajos por mes y por día de la semana, ingresos, gastos, utilidad, ticket promedio |
| **Ajustes** | Datos del negocio, mensaje de recordatorio, usuarios, respaldo y bitácora |

**Cómo se generan los recordatorios:** al completar un *Mantenimiento preventivo* o una *Instalación*,
la app programa el próximo aviso para ese equipo (6 meses después; se cambia en Ajustes). Para clientes
antiguos, escriba la fecha del último mantenimiento al registrar el equipo.

## Seguridad y datos de clientes

- Los datos se guardan **cifrados** (AES-256) en el dispositivo; sin clave no se pueden leer.
- Cada persona entra con su usuario y clave. Tras 5 intentos fallidos el acceso se bloquea temporalmente.
- La sesión se bloquea sola a los 10 minutos sin uso.
- **Administrador**: todo. **Técnico**: agenda, clientes, avisos e inventario; no ve caja, reportes ni ajustes, y no puede borrar ni exportar.
- **Bitácora**: registra quién hizo cada acción importante (cobros, cierres, exportaciones, borrados).
- Datos personales: cada cliente tiene su casilla de autorización para recibir mensajes; se pueden descargar o eliminar sus datos desde su ficha.
- ⚠️ Si se olvida la clave del administrador, los datos **no se pueden recuperar**. Anótela en un lugar seguro.

## Respaldo

Los datos viven **solo en el dispositivo donde se usa la app** (no se sincronizan entre equipos).
En **Ajustes → Descargar respaldo cifrado** se baja un archivo que se puede guardar en Drive y
restaurar en otro dispositivo con las mismas claves. Hágalo al menos una vez por semana.
