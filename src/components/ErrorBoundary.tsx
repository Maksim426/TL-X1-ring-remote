import React from 'react';
import {AlertTriangle, RotateCcw} from 'lucide-react';

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

interface ErrorBoundaryProps {
  children: React.ReactNode;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = {hasError: false, message: ''};
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || 'Непредвиденная ошибка интерфейса.',
    };
  }

  handleReset = (): void => {
    this.setState({hasError: false, message: ''});
  };

  render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div
          className="min-h-screen flex items-center justify-center p-6"
          style={{backgroundColor: 'var(--wn-bg)', color: 'var(--wn-text)'}}
        >
          <div className="wn-panel max-w-lg w-full space-y-4">
            <div className="flex items-center gap-3">
              <AlertTriangle className="w-5 h-5 shrink-0" style={{color: 'var(--wn-err)'}} />
              <h1 className="text-lg font-semibold" style={{fontFamily: 'var(--font-display)'}}>
                Произошёл сбой интерфейса
              </h1>
            </div>
            <p className="text-sm wn-muted leading-relaxed">
              Приложение безопасно перехватило ошибку и сохранило ваши настройки. Вы можете
              восстановить экран без перезагрузки страницы.
            </p>
            <div className="wn-sub p-3 text-xs wn-tabular break-words">{this.state.message}</div>
            <div className="flex items-center gap-2">
              <button type="button" className="wn-btn wn-btn-primary" onClick={this.handleReset}>
                <RotateCcw className="w-4 h-4" />
                Восстановить экран
              </button>
              <button
                type="button"
                className="wn-btn"
                onClick={() => window.location.reload()}
              >
                Обновить страницу
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
