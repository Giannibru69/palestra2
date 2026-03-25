import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { toast } from 'sonner';
import { loginCliente, getSettings } from '@/lib/api';
import { Activity, Lock, ArrowRight } from 'lucide-react';

export default function ClienteLanding() {
  const navigate = useNavigate();
  const [pin, setPin] = useState(['', '', '', '', '', '']);
  const [loading, setLoading] = useState(false);
  const [settings, setSettings] = useState(null);

  useEffect(() => {
    // Check if already logged in
    const clienteData = localStorage.getItem('cliente');
    if (clienteData) {
      navigate('/dashboard');
    }
    
    // Load gym settings
    loadSettings();
  }, [navigate]);

  const loadSettings = async () => {
    try {
      const data = await getSettings();
      setSettings(data);
    } catch (error) {
      console.error('Error loading settings:', error);
    }
  };

  const handlePinChange = (index, value) => {
    if (value.length > 1) {
      // Handle paste
      const pastedValue = value.slice(0, 6);
      const newPin = [...pin];
      for (let i = 0; i < pastedValue.length && index + i < 6; i++) {
        if (/^\d$/.test(pastedValue[i])) {
          newPin[index + i] = pastedValue[i];
        }
      }
      setPin(newPin);
      
      // Focus last filled input or next empty
      const nextIndex = Math.min(index + pastedValue.length, 5);
      document.getElementById(`pin-${nextIndex}`)?.focus();
      return;
    }

    if (!/^\d*$/.test(value)) return;

    const newPin = [...pin];
    newPin[index] = value;
    setPin(newPin);

    // Auto-focus next input
    if (value && index < 5) {
      document.getElementById(`pin-${index + 1}`)?.focus();
    }
  };

  const handleKeyDown = (index, e) => {
    if (e.key === 'Backspace' && !pin[index] && index > 0) {
      document.getElementById(`pin-${index - 1}`)?.focus();
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const fullPin = pin.join('');
    
    if (fullPin.length !== 6) {
      toast.error('Inserisci il PIN completo di 6 cifre');
      return;
    }

    setLoading(true);
    try {
      const cliente = await loginCliente(fullPin);
      localStorage.setItem('cliente', JSON.stringify(cliente));
      toast.success(`Benvenuto, ${cliente.nome}!`);
      navigate('/dashboard');
    } catch (error) {
      console.error('Login error:', error);
      toast.error(error.response?.data?.detail || 'PIN non valido o abbonamento non attivo');
      setPin(['', '', '', '', '', '']);
      document.getElementById('pin-0')?.focus();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen hero-bg flex flex-col">
      {/* Header */}
      <header className="p-6">
        <div className="flex items-center gap-3">
          {(settings?.logo_base64 || settings?.logo_url) ? (
            <img 
              src={settings.logo_base64 || settings.logo_url} 
              alt={settings.gym_name} 
              className="h-10 w-auto object-contain"
            />
          ) : (
            <div className="w-10 h-10 rounded-full bg-primary flex items-center justify-center">
              <Activity className="w-5 h-5 text-primary-foreground" />
            </div>
          )}
          <span className="font-heading text-xl text-foreground">
            {settings?.gym_name || 'PilatesFlow'}
          </span>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 flex items-center justify-center p-6">
        <div className="w-full max-w-md animate-fade-in">
          <Card className="border-0 shadow-xl bg-white/90 backdrop-blur-sm">
            <CardHeader className="text-center pb-2">
              <div className="mx-auto w-16 h-16 rounded-full bg-primary/10 flex items-center justify-center mb-4">
                <Lock className="w-8 h-8 text-primary" />
              </div>
              <CardTitle className="font-heading text-2xl">
                Accedi alle Prenotazioni
              </CardTitle>
              <CardDescription className="text-base mt-2">
                Inserisci il PIN ricevuto per accedere al tuo calendario
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              <form onSubmit={handleSubmit} className="space-y-8">
                {/* PIN Input */}
                <div className="flex justify-center gap-2">
                  {pin.map((digit, index) => (
                    <Input
                      key={index}
                      id={`pin-${index}`}
                      data-testid={`pin-input-${index}`}
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      value={digit}
                      onChange={(e) => handlePinChange(index, e.target.value)}
                      onKeyDown={(e) => handleKeyDown(index, e)}
                      className="w-12 h-14 text-center text-2xl font-bold border-2 rounded-xl 
                               focus:border-primary focus:ring-4 focus:ring-primary/20 transition-all"
                      autoFocus={index === 0}
                    />
                  ))}
                </div>

                {/* Submit Button */}
                <Button
                  type="submit"
                  data-testid="login-btn"
                  disabled={loading || pin.join('').length !== 6}
                  className="w-full h-14 rounded-full text-lg font-medium bg-primary hover:bg-primary/90
                           transition-all duration-200 active:scale-95"
                >
                  {loading ? (
                    <div className="spinner" />
                  ) : (
                    <>
                      Accedi
                      <ArrowRight className="ml-2 w-5 h-5" />
                    </>
                  )}
                </Button>
              </form>

              {/* Info */}
              <p className="text-center text-sm text-muted-foreground mt-6">
                Non hai un PIN? Contatta la palestra per registrarti.
              </p>
            </CardContent>
          </Card>

          {/* Admin Link */}
          <div className="text-center mt-8">
            <Button
              variant="ghost"
              data-testid="admin-link"
              onClick={() => navigate('/admin')}
              className="text-muted-foreground hover:text-foreground"
            >
              Area Amministrazione
            </Button>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="p-6 text-center text-sm text-muted-foreground">
        {settings?.address && <p>{settings.address}</p>}
        {settings?.phone && <p className="mt-1">Tel: {settings.phone}</p>}
        <p className="mt-2">Lunedì - Venerdì: 8:00 - 20:00</p>
      </footer>
    </div>
  );
}
