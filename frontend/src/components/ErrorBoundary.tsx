import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { Button } from './ui'
import { traducirSinHook } from '../i18n/traducirSinHook'
import './ErrorBoundary.css'

interface ErrorBoundaryProps {
  children?: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
  error: Error | null
}

export default class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Log to console in dev; Sentry would capture in prod via its own error boundary
    console.error('[ErrorBoundary]', error, info.componentStack)
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="erroboun-envoltorio">
          <div className="erroboun-icono">⚠️</div>
          <h2 className="erroboun-titulo">{traducirSinHook('errorboundary.algo_fue_mal')}</h2>
          <p className="erroboun-descripcion">
            {traducirSinHook('errorboundary.se_produjo_un_error_inesperado')}
          </p>
          <Button onClick={() => window.location.reload()}>
            {traducirSinHook('errorboundary.recargar_pagina')}
          </Button>
          {import.meta.env.DEV && this.state.error && (
            <pre className="erroboun-detalle-error">
              {this.state.error.toString()}
            </pre>
          )}
        </div>
      )
    }
    return this.props.children
  }
}
