// Modulos virtuales del plugin `i18n-respaldos` (vite.config.js). Fichero sin
// import/export a proposito: asi la declaracion es global y no una ampliacion.
// Entradas inglesas de las claves que el castellano no tiene traducidas.
declare module 'virtual:i18n-respaldo-en' {
  const respaldo: Record<string, Record<string, unknown>>
  export default respaldo
}
// PENDIENTE 55: entradas castellanas de las claves que el ingles no resuelve
// (ultimo respaldo sin descargar el castellano entero).
declare module 'virtual:i18n-respaldo-es' {
  const respaldo: Record<string, Record<string, unknown>>
  export default respaldo
}
