/**
 * OfflineIndicator — estado de red y cola offline de imputaciones
 * (`services/offlineQueue`, la única cola que la app usa).
 *
 * - Pastilla de estado con el número de imputaciones pendientes
 * - Detalle desplegable con el resultado de la última sincronización
 * - Botón de sincronización manual
 * - 30-11-2026 (Auditorías F4): también lo que queda por subir de auditorías hechas sin conexión (se sube solo al
 *   volver la red; lo que está en conflicto o con error se resuelve en Auditorías › Sin conexión)
 */

import { useState } from 'react';
import { syncPending } from '../services/offlineQueue';
import useOfflineSync from '../hooks/useOfflineSync';
import api from '../services/api';
import { useAppT } from '../i18n/AppLangContext';
import { Button } from './ui'
import './OfflineIndicator.css'

type ResultadoDeSync = Awaited<ReturnType<typeof syncPending>>;

export default function OfflineIndicator() {
  const t = useAppT();
  const { isOnline, pendingCount: imputacionesPendientes, pendingAudits, refresh } = useOfflineSync();
  const totalPending = imputacionesPendientes + pendingAudits;
  const [expanded, setExpanded] = useState(false);
  const [manualSyncing, setManualSyncing] = useState(false);
  const [lastSyncResult, setLastSyncResult] = useState<ResultadoDeSync | null>(null);

  const handleManualSync = async () => {
    setManualSyncing(true);
    try {
      setLastSyncResult(await syncPending(api));
    } catch (e) {
      console.error('[OfflineIndicator] Manual sync error:', e);
    } finally {
      setManualSyncing(false);
      refresh();
    }
  };

  // Nothing to show when online and no pending entries
  if (isOnline && totalPending === 0) {
    return null;
  }

  return (
    <div
      className="offlindi-envoltorio"
    >
      {/* Main status pill */}
      <div className={`offlindi-banner offline-indicator-banner offline-indicator-estado${isOnline ? '' : ' offline-indicator-estado--sin-conexion'}`}
        role="button"
        tabIndex={0}
        onClick={() => setExpanded(!expanded)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            setExpanded((prev) => !prev);
          }
        }}
      >
        {/* Pulsing dot */}
        <span className={`offlindi-punto-estado offline-indicator-punto${isOnline ? '' : ' offline-indicator-punto--sin-conexion'}`}
        />

        <span className={`offlindi-texto-estado ${isOnline ? 'offline-indicator-estado-conectado' : 'offline-indicator-estado-desconectado'}`}
        >
          {isOnline ? t('offline_indicator.online') : t('offline_indicator.offline')}
        </span>

        {manualSyncing && (
          <span className="offlindi-estado-sincronizando">{t('offline_indicator.syncing')}</span>
        )}

        {totalPending > 0 && (
          <span
            className="offlindi-barra-progreso"
          >
            {totalPending}
          </span>
        )}

        {/* Expand indicator */}
        <span className="offlindi-nota-secundaria">
          {expanded ? '▼' : '▶'}
        </span>
      </div>

      {/* Expanded details */}
      {expanded && (
        <div className="ds-card ds-card--compacto offline-indicator-detalle"
        >
          {/* Stats */}
          <div className="offlindi-bloque-separado">
            <div className="offlindi-fila-extremos">
              <span>{t('offline_indicator.pending_operations')}</span>
              <strong className="u-warning">{imputacionesPendientes}</strong>
            </div>
            {pendingAudits > 0 && (
              <div className="offlindi-fila-extremos">
                <span>{t('offline_indicator.auditorias_pendientes')}</span>
                <strong className="u-warning">{pendingAudits}</strong>
              </div>)}
          </div>

          {/* Last sync result */}
          {lastSyncResult && (
            <div className="offlindi-bloque-separado-final">
              <div className="offlindi-titulo-ultima-sincronizacion">{t('offline_indicator.last_sync')}</div>
              <div>{t('offline_indicator.synced_count', { count: lastSyncResult.synced })}</div>
              {lastSyncResult.failed > 0 && (
                <div className="u-danger">{t('offline_indicator.failed_count', { count: lastSyncResult.failed })}</div>
              )}
            </div>
          )}

          {/* Sync button */}
          {isOnline && imputacionesPendientes > 0 && (
            <Button size="sm" className="offlindi-boton-ancho"
              onClick={handleManualSync}
              loading={manualSyncing}
            >
              {manualSyncing ? t('offline_indicator.syncing_now') : t('offline_indicator.sync_now_btn')}
            </Button>
          )}

          {isOnline && totalPending === 0 && (
            <div className="offlindi-pie-panel">
              {t('offline_indicator.all_synced')}
            </div>
          )}
        </div>
      )}

      <style>{`
        @keyframes pulse-glow {
          0%, 100% { box-shadow: 0 0 6px var(--success); opacity: 1; }
          50% { box-shadow: 0 0 12px var(--success); opacity: 0.8; }
        }
        @keyframes pulse-glow-offline {
          0%, 100% { box-shadow: 0 0 6px var(--danger); opacity: 1; }
          50% { box-shadow: 0 0 12px var(--danger); opacity: 0.8; }
        }
        @keyframes pulse {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.8; }
        }
      `}</style>
    </div>
  );
}
