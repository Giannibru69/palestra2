import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui/dialog';
import { toast } from 'sonner';
import { 
  getSlotsForCliente, 
  getPrenotazioniCliente, 
  createPrenotazione, 
  cancelPrenotazione,
  addToListaAttesa,
  getSettings,
  getTipiLezione,
  createRichiestaExtra,
  getRichiesteCliente,
  getTicketRecuperoCliente,
  createPrenotazioneRecupero,
  createPayment,
  getPaymentStatus,
  capturePayPalPayment,
  richiediPagamentoCash,
  getClienteCalendario
} from '@/lib/api';
import { 
  Calendar, 
  Clock, 
  ChevronLeft, 
  ChevronRight, 
  LogOut, 
  User, 
  Users,
  CheckCircle,
  XCircle,
  Activity,
  Dumbbell,
  CreditCard,
  AlertCircle,
  Ban,
  Ticket,
  Gift,
  Loader2,
  Banknote,
  Clock as ClockIcon
} from 'lucide-react';
import { format, addDays, startOfWeek, isSameDay, isWeekend, parseISO, isBefore } from 'date-fns';
import { it } from 'date-fns/locale';

const LESSON_ICONS = {
  pilates_macchinari: Activity,
  pilates_tappetino: Activity,
  fitness: Dumbbell,
  yoga: User
};

const LESSON_COLORS = {
  pilates_macchinari: 'bg-emerald-100 text-emerald-700 border-emerald-200',
  pilates_tappetino: 'bg-teal-100 text-teal-700 border-teal-200',
  fitness: 'bg-orange-100 text-orange-700 border-orange-200',
  yoga: 'bg-purple-100 text-purple-700 border-purple-200'
};

export default function ClienteDashboard() {
  const navigate = useNavigate();
  const [cliente, setCliente] = useState(null);
  const [selectedDate, setSelectedDate] = useState(new Date());
  const [weekStart, setWeekStart] = useState(startOfWeek(new Date(), { weekStartsOn: 1 }));
  const [slots, setSlots] = useState([]);
  const [limits, setLimits] = useState({});
  const [prenotazioni, setPrenotazioni] = useState([]);
  const [loading, setLoading] = useState(true);
  const [settings, setSettings] = useState(null);
  const [tipiLezione, setTipiLezione] = useState({});
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [bookingDialog, setBookingDialog] = useState(false);
  const [cancelDialog, setCancelDialog] = useState(false);
  const [selectedBooking, setSelectedBooking] = useState(null);
  const [filterType, setFilterType] = useState('all');
  const [richiesteExtra, setRichiesteExtra] = useState([]);
  const [extraDialog, setExtraDialog] = useState(false);
  const [blockedDay, setBlockedDay] = useState(false);
  const [blockReason, setBlockReason] = useState('');
  const [ticketRecupero, setTicketRecupero] = useState([]);
  const [recuperoDialog, setRecuperoDialog] = useState(false);
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [paymentDialog, setPaymentDialog] = useState(false);
  const [selectedRichiestaForPayment, setSelectedRichiestaForPayment] = useState(null);

  useEffect(() => {
    const clienteData = localStorage.getItem('cliente');
    if (!clienteData) {
      navigate('/');
      return;
    }
    setCliente(JSON.parse(clienteData));
  }, [navigate]);

  const loadData = useCallback(async () => {
    if (!cliente) return;
    
    setLoading(true);
    try {
      const dateStr = format(selectedDate, 'yyyy-MM-dd');
      const [slotsData, prenotazioniData, settingsData, tipiData, richiesteData, ticketData] = await Promise.all([
        getSlotsForCliente(dateStr, cliente.id),
        getPrenotazioniCliente(cliente.id),
        getSettings(),
        getTipiLezione(),
        getRichiesteCliente(cliente.id),
        getTicketRecuperoCliente(cliente.id)
      ]);
      
      setSlots(slotsData.slots || []);
      setLimits(slotsData.limits || {});
      setBlockedDay(slotsData.blocked_day || false);
      setBlockReason(slotsData.block_reason || '');
      setPrenotazioni(prenotazioniData || []);
      setSettings(settingsData);
      setTipiLezione(tipiData);
      setRichiesteExtra(richiesteData || []);
      setTicketRecupero(ticketData || []);
    } catch (error) {
      console.error('Error loading data:', error);
      toast.error('Errore nel caricamento dei dati');
    } finally {
      setLoading(false);
    }
  }, [cliente, selectedDate]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Check for payment return from Stripe/PayPal
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const paymentStatus = urlParams.get('payment');
    const sessionId = urlParams.get('session_id');
    const paypalToken = urlParams.get('token'); // PayPal returns token param
    const payerId = urlParams.get('PayerID'); // PayPal returns PayerID when approved
    
    if (paymentStatus === 'success' && (sessionId || paypalToken)) {
      const checkPayment = async () => {
        try {
          let completed = false;
          
          if (sessionId) {
            // Stripe payment - poll status until completed
            let attempts = 0;
            const maxAttempts = 5;
            
            while (!completed && attempts < maxAttempts) {
              const status = await getPaymentStatus(sessionId);
              if (status.status === 'completed') {
                toast.success('Pagamento completato!', {
                  description: 'La tua lezione extra è stata confermata.'
                });
                completed = true;
              } else {
                await new Promise(r => setTimeout(r, 2000));
                attempts++;
              }
            }
          } else if (paypalToken && payerId) {
            // PayPal payment - need to capture
            try {
              const captureResult = await capturePayPalPayment(paypalToken);
              if (captureResult.success) {
                toast.success('Pagamento PayPal completato!', {
                  description: 'La tua lezione extra è stata confermata.'
                });
                completed = true;
              } else {
                toast.error('Errore nel completamento del pagamento PayPal');
              }
            } catch (captureError) {
              console.error('PayPal capture error:', captureError);
              toast.error('Errore nel completamento del pagamento PayPal');
            }
          } else if (paypalToken && !payerId) {
            // PayPal cancelled or issue
            toast.info('Pagamento PayPal non completato');
          }
          
          if (!completed && sessionId) {
            toast.info('Pagamento in elaborazione', {
              description: 'Il tuo pagamento è in fase di verifica.'
            });
          }
          
          // Clean URL and reload data
          window.history.replaceState({}, '', window.location.pathname);
          await loadData();
        } catch (error) {
          console.error('Error checking payment:', error);
          toast.error('Errore nella verifica del pagamento');
          window.history.replaceState({}, '', window.location.pathname);
        }
      };
      checkPayment();
    } else if (paymentStatus === 'cancelled') {
      toast.info('Pagamento annullato');
      window.history.replaceState({}, '', window.location.pathname);
    }
  }, [loadData]);

  const handleLogout = () => {
    localStorage.removeItem('cliente');
    navigate('/');
  };

  const handlePrevWeek = () => {
    const newWeekStart = addDays(weekStart, -7);
    setWeekStart(newWeekStart);
    setSelectedDate(newWeekStart);
  };

  const handleNextWeek = () => {
    const newWeekStart = addDays(weekStart, 7);
    setWeekStart(newWeekStart);
    setSelectedDate(newWeekStart);
  };

  const handleDateSelect = (date) => {
    if (!isWeekend(date)) {
      setSelectedDate(date);
    }
  };

  const handleBookSlot = (slot) => {
    setSelectedSlot(slot);
    
    // Check if user has available recovery tickets
    const availableTickets = ticketRecupero.filter(t => !t.utilizzato);
    
    // Check if weekly limit reached - show extra booking option or recovery option
    if (limits.weekly_bookings >= limits.max_weekly && slot.posti_disponibili > 0) {
      // If has recovery tickets, show recovery option first
      if (availableTickets.length > 0) {
        setRecuperoDialog(true);
      } else {
        setExtraDialog(true);
      }
    } else {
      setBookingDialog(true);
    }
  };

  const handleUseRecoveryTicket = (ticket) => {
    setSelectedTicket(ticket);
    setRecuperoDialog(false);
    // Confirm the recovery booking
    confirmRecoveryBooking(ticket);
  };

  const confirmRecoveryBooking = async (ticket) => {
    if (!selectedSlot || !cliente || !ticket) return;
    
    try {
      await createPrenotazioneRecupero({
        cliente_id: cliente.id,
        ticket_id: ticket.id,
        tipo_lezione: selectedSlot.tipo_lezione,
        data: format(selectedDate, 'yyyy-MM-dd'),
        ora_inizio: selectedSlot.ora_inizio
      });
      
      toast.success('Prenotazione di recupero confermata!', {
        description: 'Il ticket è stato utilizzato con successo.'
      });
      setSelectedSlot(null);
      setSelectedTicket(null);
      loadData();
    } catch (error) {
      console.error('Error creating recovery booking:', error);
      toast.error(error.response?.data?.detail || 'Errore nella prenotazione di recupero');
    }
  };

  const confirmBooking = async () => {
    if (!selectedSlot || !cliente) return;
    
    try {
      await createPrenotazione({
        cliente_id: cliente.id,
        tipo_lezione: selectedSlot.tipo_lezione,
        data: format(selectedDate, 'yyyy-MM-dd'),
        ora_inizio: selectedSlot.ora_inizio
      });
      
      toast.success('Prenotazione confermata!');
      setBookingDialog(false);
      setSelectedSlot(null);
      loadData();
    } catch (error) {
      console.error('Error creating booking:', error);
      toast.error(error.response?.data?.detail || 'Errore nella prenotazione');
    }
  };

  const handleRequestExtra = async () => {
    if (!selectedSlot || !cliente) return;
    
    try {
      await createRichiestaExtra({
        cliente_id: cliente.id,
        tipo_lezione: selectedSlot.tipo_lezione,
        data: format(selectedDate, 'yyyy-MM-dd'),
        ora_inizio: selectedSlot.ora_inizio
      });
      
      toast.success('Richiesta inviata! La palestra ti contatterà per confermare.');
      setExtraDialog(false);
      setSelectedSlot(null);
      loadData();
    } catch (error) {
      console.error('Error requesting extra lesson:', error);
      toast.error(error.response?.data?.detail || 'Errore nella richiesta');
    }
  };

  const handlePayment = async (richiesta, method) => {
    setPaymentLoading(true);
    try {
      const result = await createPayment(richiesta.id, method);
      
      if (result.success && result.checkout_url) {
        // Redirect to payment page
        window.location.href = result.checkout_url;
      } else {
        toast.error('Errore nella creazione del pagamento');
      }
    } catch (error) {
      console.error('Payment error:', error);
      toast.error(error.response?.data?.detail || 'Errore nel pagamento');
    } finally {
      setPaymentLoading(false);
      setPaymentDialog(false);
    }
  };

  const handlePaymentCash = async (richiesta) => {
    setPaymentLoading(true);
    try {
      await richiediPagamentoCash(richiesta.id);
      toast.success('Richiesta pagamento in contanti inviata!', {
        description: 'In attesa di conferma dall\'admin.'
      });
      setPaymentDialog(false);
      loadData();
    } catch (error) {
      console.error('Cash payment error:', error);
      toast.error(error.response?.data?.detail || 'Errore nella richiesta');
    } finally {
      setPaymentLoading(false);
    }
  };

  const openPaymentDialog = (richiesta) => {
    setSelectedRichiestaForPayment(richiesta);
    setPaymentDialog(true);
  };

  const handleAddToWaitlist = async () => {
    if (!selectedSlot || !cliente) return;
    
    try {
      await addToListaAttesa({
        cliente_id: cliente.id,
        tipo_lezione: selectedSlot.tipo_lezione,
        data: format(selectedDate, 'yyyy-MM-dd'),
        ora_inizio: selectedSlot.ora_inizio
      });
      
      toast.success('Aggiunto alla lista d\'attesa!');
      setBookingDialog(false);
      setSelectedSlot(null);
    } catch (error) {
      console.error('Error adding to waitlist:', error);
      toast.error(error.response?.data?.detail || 'Errore nell\'aggiunta alla lista d\'attesa');
    }
  };

  const handleCancelBooking = (booking) => {
    setSelectedBooking(booking);
    setCancelDialog(true);
  };

  const confirmCancel = async () => {
    if (!selectedBooking || !cliente) return;
    
    try {
      const result = await cancelPrenotazione(selectedBooking.id, cliente.id);
      
      if (result.can_recover && result.ticket_id) {
        toast.success('Prenotazione cancellata!', {
          description: 'Hai ricevuto un ticket di recupero via email. Puoi usarlo per prenotare una nuova lezione.',
          duration: 6000
        });
      } else if (!result.can_recover) {
        toast.warning('Prenotazione cancellata', {
          description: 'Cancellazione tardiva: non hai diritto a un recupero.',
          duration: 5000
        });
      }
      
      setCancelDialog(false);
      setSelectedBooking(null);
      loadData();
    } catch (error) {
      console.error('Error canceling booking:', error);
      toast.error(error.response?.data?.detail || 'Errore nella cancellazione');
    }
  };

  const weekDays = Array.from({ length: 5 }, (_, i) => addDays(weekStart, i));

  const filteredSlots = filterType === 'all' 
    ? slots 
    : slots.filter(s => s.tipo_lezione === filterType);

  // Group slots by time
  const slotsByTime = filteredSlots.reduce((acc, slot) => {
    if (!acc[slot.ora_inizio]) {
      acc[slot.ora_inizio] = [];
    }
    acc[slot.ora_inizio].push(slot);
    return acc;
  }, {});

  const upcomingBookings = prenotazioni
    .filter(p => {
      const bookingDate = parseISO(p.data);
      return !isBefore(bookingDate, new Date()) || isSameDay(bookingDate, new Date());
    })
    .sort((a, b) => {
      const dateA = parseISO(a.data);
      const dateB = parseISO(b.data);
      return dateA - dateB || a.ora_inizio.localeCompare(b.ora_inizio);
    })
    .slice(0, 3);

  if (!cliente) return null;

  return (
    <div className="min-h-screen bg-background pb-20 lg:pb-8">
      {/* Header */}
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-sm border-b border-border">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              {(settings?.logo_base64 || settings?.logo_url) ? (
                <img 
                  src={settings.logo_base64 || settings.logo_url} 
                  alt={settings.gym_name} 
                  className="h-8 w-auto object-contain"
                />
              ) : (
                <Activity className="w-8 h-8 text-primary" />
              )}
              <span className="font-heading text-lg hidden sm:block">
                {settings?.gym_name || 'PilatesFlow'}
              </span>
            </div>
            
            <div className="flex items-center gap-4">
              <div className="text-right hidden sm:block">
                <p className="text-sm font-medium">{cliente.nome} {cliente.cognome}</p>
                <p className="text-xs text-muted-foreground">{cliente.email}</p>
              </div>
              <Button
                variant="ghost"
                size="icon"
                data-testid="logout-btn"
                onClick={handleLogout}
                className="text-muted-foreground hover:text-foreground"
              >
                <LogOut className="w-5 h-5" />
              </Button>
            </div>
          </div>
        </div>
      </header>

      <main className="container mx-auto px-4 py-6 space-y-6">
        {/* Welcome & Limits Card */}
        <Card className="border-0 shadow-sm bg-gradient-to-br from-primary/5 to-transparent">
          <CardContent className="p-6">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div>
                <h1 className="font-heading text-2xl text-foreground">
                  Ciao, {cliente.nome}!
                </h1>
                <p className="text-muted-foreground mt-1">
                  Prenota le tue lezioni per questa settimana
                </p>
              </div>
              
              <div className="flex items-center gap-2 text-sm">
                <Badge variant="outline" className="px-3 py-1">
                  <Calendar className="w-3 h-3 mr-1" />
                  {limits.weekly_bookings || 0}/{limits.max_weekly || 3} settimanali
                </Badge>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Upcoming Bookings */}
        {(upcomingBookings.length > 0 || richiesteExtra.filter(r => r.stato === 'pagata').length > 0) && (
          <div className="space-y-3">
            <h2 className="font-heading text-lg">Prossime Lezioni</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {/* Regular bookings */}
              {upcomingBookings.map((booking, index) => {
                const Icon = LESSON_ICONS[booking.tipo_lezione] || Activity;
                return (
                  <Card 
                    key={booking.id} 
                    className={`border shadow-sm animate-fade-in stagger-${index + 1}`}
                  >
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between">
                        <div className="flex items-start gap-3">
                          <div className={`p-2 rounded-lg ${LESSON_COLORS[booking.tipo_lezione]}`}>
                            <Icon className="w-4 h-4" />
                          </div>
                          <div>
                            <p className="font-medium text-sm">{booking.tipo_lezione_nome}</p>
                            <p className="text-xs text-muted-foreground mt-1">
                              {format(parseISO(booking.data), 'EEEE d MMM', { locale: it })}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {booking.ora_inizio} - {booking.ora_fine}
                            </p>
                          </div>
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          data-testid={`cancel-booking-${booking.id}`}
                          onClick={() => handleCancelBooking(booking)}
                          className="text-destructive hover:text-destructive hover:bg-destructive/10"
                        >
                          <XCircle className="w-4 h-4" />
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
              {/* Paid extra lessons */}
              {richiesteExtra.filter(r => r.stato === 'pagata').map((extra, index) => {
                const Icon = LESSON_ICONS[extra.tipo_lezione] || Activity;
                return (
                  <Card 
                    key={extra.id} 
                    className={`border shadow-sm border-green-200 bg-green-50/30 animate-fade-in stagger-${upcomingBookings.length + index + 1}`}
                  >
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between">
                        <div className="flex items-start gap-3">
                          <div className={`p-2 rounded-lg ${LESSON_COLORS[extra.tipo_lezione]}`}>
                            <Icon className="w-4 h-4" />
                          </div>
                          <div>
                            <p className="font-medium text-sm">{extra.tipo_lezione_nome}</p>
                            <p className="text-xs text-muted-foreground mt-1">
                              {format(parseISO(extra.data), 'EEEE d MMM', { locale: it })}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {extra.ora_inizio} - {extra.ora_fine}
                            </p>
                          </div>
                        </div>
                        <Badge className="bg-green-100 text-green-700 text-xs">
                          <CheckCircle className="w-3 h-3 mr-1" />
                          Extra
                        </Badge>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          </div>
        )}

        {/* Recovery Tickets Available */}
        {ticketRecupero.filter(t => !t.utilizzato).length > 0 && (
          <Card className="border-0 shadow-sm bg-gradient-to-br from-green-50 to-transparent" data-testid="recovery-tickets-card">
            <CardHeader className="pb-2">
              <CardTitle className="font-heading text-lg flex items-center gap-2">
                <Ticket className="w-5 h-5 text-green-600" />
                Ticket di Recupero Disponibili
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground mb-4">
                Hai dei ticket di recupero! Usali per prenotare una lezione gratuita anche se hai raggiunto il limite settimanale.
              </p>
              <div className="space-y-2">
                {ticketRecupero.filter(t => !t.utilizzato).map((ticket) => (
                  <div key={ticket.id} className="flex items-center justify-between p-3 bg-white rounded-lg border border-green-200">
                    <div className="flex items-center gap-3">
                      <div className="p-2 rounded-full bg-green-100">
                        <Gift className="w-4 h-4 text-green-600" />
                      </div>
                      <div>
                        <p className="font-medium text-sm">{ticket.tipo_lezione_nome}</p>
                        <p className="text-xs text-muted-foreground">
                          Motivo: {ticket.motivo}
                        </p>
                        <p className="text-xs text-green-600">
                          Scade il: {format(parseISO(ticket.data_scadenza), 'd MMM yyyy', { locale: it })}
                        </p>
                      </div>
                    </div>
                    <Badge className="bg-green-100 text-green-700 hover:bg-green-100">
                      <CheckCircle className="w-3 h-3 mr-1" />
                      Disponibile
                    </Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Week Calendar */}
        <Card className="border-0 shadow-sm">
          <CardHeader className="pb-4">
            <div className="flex items-center justify-between">
              <CardTitle className="font-heading text-lg flex items-center gap-2">
                <Calendar className="w-5 h-5 text-primary" />
                Calendario
              </CardTitle>
              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="icon"
                  data-testid="prev-week-btn"
                  onClick={handlePrevWeek}
                  className="h-8 w-8"
                >
                  <ChevronLeft className="w-4 h-4" />
                </Button>
                <span className="text-sm font-medium min-w-[120px] text-center">
                  {format(weekStart, 'd MMM', { locale: it })} - {format(addDays(weekStart, 4), 'd MMM yyyy', { locale: it })}
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  data-testid="next-week-btn"
                  onClick={handleNextWeek}
                  className="h-8 w-8"
                >
                  <ChevronRight className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent className="pt-0">
            {/* Week Days */}
            <div className="grid grid-cols-5 gap-2 mb-6">
              {weekDays.map((date) => (
                <button
                  key={date.toISOString()}
                  data-testid={`day-${format(date, 'yyyy-MM-dd')}`}
                  onClick={() => handleDateSelect(date)}
                  className={`p-3 rounded-xl text-center transition-all duration-200
                    ${isSameDay(date, selectedDate) 
                      ? 'bg-primary text-primary-foreground shadow-md' 
                      : 'bg-secondary/50 hover:bg-secondary'
                    }
                    ${isSameDay(date, new Date()) && !isSameDay(date, selectedDate) 
                      ? 'ring-2 ring-primary' 
                      : ''
                    }
                  `}
                >
                  <span className="block text-xs uppercase tracking-wide opacity-70">
                    {format(date, 'EEEE', { locale: it }).slice(0, 3)}
                  </span>
                  <span className="block text-lg font-medium mt-1">
                    {format(date, 'd')}
                  </span>
                </button>
              ))}
            </div>

            {/* Filter Buttons */}
            <div className="flex flex-wrap gap-2 mb-6">
              <Button
                variant={filterType === 'all' ? 'default' : 'outline'}
                size="sm"
                data-testid="filter-all"
                onClick={() => setFilterType('all')}
                className="rounded-full"
              >
                Tutte
              </Button>
              {Object.entries(tipiLezione).map(([key, value]) => (
                <Button
                  key={key}
                  variant={filterType === key ? 'default' : 'outline'}
                  size="sm"
                  data-testid={`filter-${key}`}
                  onClick={() => setFilterType(key)}
                  className="rounded-full"
                >
                  {value.nome}
                </Button>
              ))}
            </div>

            {/* Slots Grid */}
            {loading ? (
              <div className="flex justify-center py-12">
                <div className="spinner" />
              </div>
            ) : blockedDay ? (
              <div className="text-center py-12 bg-red-50 rounded-xl border border-red-200">
                <Ban className="w-16 h-16 mx-auto mb-4 text-red-500" />
                <h3 className="text-lg font-semibold text-red-700 mb-2">Giorno Bloccato</h3>
                <p className="text-red-600">{blockReason || 'Questo giorno non è disponibile per le prenotazioni'}</p>
              </div>
            ) : Object.keys(slotsByTime).length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                <Calendar className="w-12 h-12 mx-auto mb-4 opacity-30" />
                <p>Nessuno slot disponibile per questo giorno</p>
              </div>
            ) : (
              <div className="space-y-4">
                {Object.entries(slotsByTime)
                  .sort(([a], [b]) => a.localeCompare(b))
                  .map(([time, timeSlots]) => (
                    <div key={time} className="space-y-2">
                      <div className="flex items-center gap-2 text-sm text-muted-foreground">
                        <Clock className="w-4 h-4" />
                        <span>{time}</span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                        {timeSlots.map((slot) => {
                          const Icon = LESSON_ICONS[slot.tipo_lezione] || Activity;
                          const isBlocked = slot.bloccato === true;
                          const isAvailable = !isBlocked && slot.posti_disponibili > 0 && slot.can_book;
                          const isFull = !isBlocked && slot.posti_disponibili === 0;
                          const canRequestExtra = !isBlocked && slot.weekly_limit_reached && slot.posti_disponibili > 0;
                          
                          return (
                            <Card 
                              key={`${slot.ora_inizio}-${slot.tipo_lezione}`}
                              className={`border transition-all duration-200 
                                ${isBlocked ? 'cursor-not-allowed bg-gray-100 border-gray-300' : 'cursor-pointer'}
                                ${!isBlocked && (isAvailable || canRequestExtra) ? 'hover:shadow-md hover:border-primary/30' : ''}
                                ${!isBlocked && !isAvailable && !canRequestExtra ? 'opacity-60' : ''}
                              `}
                              onClick={() => {
                                if (isBlocked) {
                                  toast.error('Questo orario è bloccato', {
                                    description: slot.motivo_blocco || 'Non disponibile'
                                  });
                                  return;
                                }
                                if (isAvailable) handleBookSlot(slot);
                                else if (canRequestExtra) handleBookSlot(slot);
                                else if (isFull) handleBookSlot(slot);
                              }}
                              data-testid={`slot-${slot.tipo_lezione}-${slot.ora_inizio}`}
                            >
                              <CardContent className="p-4">
                                <div className="flex items-start justify-between mb-3">
                                  <Badge 
                                    variant="outline"
                                    className={`${isBlocked ? 'bg-gray-200 text-gray-600 border-gray-300' : LESSON_COLORS[slot.tipo_lezione]} border`}
                                  >
                                    <Icon className="w-3 h-3 mr-1" />
                                    {slot.tipo_lezione_nome}
                                  </Badge>
                                </div>
                                
                                <div className="flex items-center justify-between">
                                  <div className="flex items-center gap-1 text-sm text-muted-foreground">
                                    <Users className="w-4 h-4" />
                                    <span>{slot.posti_disponibili}/{slot.capacita_totale}</span>
                                  </div>
                                  
                                  {isBlocked ? (
                                    <Badge className="bg-red-100 text-red-700 hover:bg-red-100">
                                      <XCircle className="w-3 h-3 mr-1" />
                                      Bloccato
                                    </Badge>
                                  ) : isAvailable ? (
                                    <Badge className="bg-green-100 text-green-700 hover:bg-green-100">
                                      <CheckCircle className="w-3 h-3 mr-1" />
                                      Disponibile
                                    </Badge>
                                  ) : canRequestExtra ? (
                                    <Badge className="bg-blue-100 text-blue-700 hover:bg-blue-100">
                                      <CreditCard className="w-3 h-3 mr-1" />
                                      Extra €
                                    </Badge>
                                  ) : isFull ? (
                                    <Badge variant="secondary" className="bg-orange-100 text-orange-700">
                                      Pieno
                                    </Badge>
                                  ) : (
                                    <Badge variant="secondary">
                                      Limite raggiunto
                                    </Badge>
                                  )}
                                </div>
                                
                                {isBlocked && slot.motivo_blocco && (
                                  <p className="text-xs text-gray-500 mt-2 italic">
                                    {slot.motivo_blocco}
                                  </p>
                                )}
                              </CardContent>
                            </Card>
                          );
                        })}
                      </div>
                    </div>
                  ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Pending Extra Requests */}
        {richiesteExtra.filter(r => r.stato === 'in_attesa').length > 0 && (
          <Card className="border-0 shadow-sm bg-blue-50/50">
            <CardHeader className="pb-2">
              <CardTitle className="font-heading text-lg flex items-center gap-2">
                <CreditCard className="w-5 h-5 text-blue-600" />
                Richieste Lezione Extra in Attesa
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {richiesteExtra.filter(r => r.stato === 'in_attesa').map((r) => (
                  <div key={r.id} className="flex items-center justify-between p-3 bg-white rounded-lg">
                    <div>
                      <p className="font-medium text-sm">{r.tipo_lezione_nome}</p>
                      <p className="text-xs text-muted-foreground">
                        {format(parseISO(r.data), 'd MMM', { locale: it })} alle {r.ora_inizio}
                      </p>
                    </div>
                    <Badge className="bg-orange-100 text-orange-700">In attesa di conferma</Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Approved Extra Requests - Ready to Pay */}
        {richiesteExtra.filter(r => r.stato === 'approvata').length > 0 && (
          <Card className="border-0 shadow-sm bg-green-50/50" data-testid="approved-requests-card">
            <CardHeader className="pb-2">
              <CardTitle className="font-heading text-lg flex items-center gap-2">
                <CreditCard className="w-5 h-5 text-green-600" />
                Lezioni Extra da Pagare
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {richiesteExtra.filter(r => r.stato === 'approvata').map((r) => (
                  <div key={r.id} className="flex items-center justify-between p-4 bg-white rounded-lg border border-green-200">
                    <div>
                      <p className="font-medium text-sm">{r.tipo_lezione_nome}</p>
                      <p className="text-xs text-muted-foreground">
                        {format(parseISO(r.data), 'd MMM', { locale: it })} alle {r.ora_inizio}
                      </p>
                      <p className="text-sm font-semibold text-green-600 mt-1">
                        €{settings?.extra_lesson_price || '15.00'}
                      </p>
                    </div>
                    <Button
                      onClick={() => openPaymentDialog(r)}
                      className="bg-green-600 hover:bg-green-700"
                      data-testid={`pay-btn-${r.id}`}
                    >
                      <CreditCard className="w-4 h-4 mr-2" />
                      Paga Ora
                    </Button>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Paid Extra Lessons */}
        {richiesteExtra.filter(r => r.stato === 'pagata').length > 0 && (
          <Card className="border-0 shadow-sm">
            <CardHeader className="pb-2">
              <CardTitle className="font-heading text-lg flex items-center gap-2">
                <CheckCircle className="w-5 h-5 text-green-600" />
                Lezioni Extra Pagate
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {richiesteExtra.filter(r => r.stato === 'pagata').map((r) => (
                  <div key={r.id} className="flex items-center justify-between p-3 bg-green-50 rounded-lg">
                    <div>
                      <p className="font-medium text-sm">{r.tipo_lezione_nome}</p>
                      <p className="text-xs text-muted-foreground">
                        {format(parseISO(r.data), 'd MMM', { locale: it })} alle {r.ora_inizio}
                      </p>
                    </div>
                    <Badge className="bg-green-100 text-green-700">
                      <CheckCircle className="w-3 h-3 mr-1" />
                      Pagata
                    </Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Waiting for Cash Payment Confirmation */}
        {richiesteExtra.filter(r => r.stato === 'in_attesa_cash').length > 0 && (
          <Card className="border-0 shadow-sm bg-yellow-50/50">
            <CardHeader className="pb-2">
              <CardTitle className="font-heading text-lg flex items-center gap-2">
                <ClockIcon className="w-5 h-5 text-yellow-600" />
                In Attesa di Conferma Pagamento
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {richiesteExtra.filter(r => r.stato === 'in_attesa_cash').map((r) => (
                  <div key={r.id} className="flex items-center justify-between p-3 bg-yellow-50 rounded-lg border border-yellow-200">
                    <div>
                      <p className="font-medium text-sm">{r.tipo_lezione_nome}</p>
                      <p className="text-xs text-muted-foreground">
                        {format(parseISO(r.data), 'd MMM', { locale: it })} alle {r.ora_inizio}
                      </p>
                    </div>
                    <Badge className="bg-yellow-100 text-yellow-700">
                      <Banknote className="w-3 h-3 mr-1" />
                      Pagamento Contanti - In Attesa
                    </Badge>
                  </div>
                ))}
              </div>
              <p className="text-xs text-muted-foreground mt-3">
                La prenotazione sarà confermata dopo la verifica del pagamento da parte dell'admin.
              </p>
            </CardContent>
          </Card>
        )}
      </main>

      {/* Booking Dialog */}
      <Dialog open={bookingDialog} onOpenChange={setBookingDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading">
              {selectedSlot?.posti_disponibili === 0 ? 'Lista d\'Attesa' : 'Conferma Prenotazione'}
            </DialogTitle>
            <DialogDescription>
              {selectedSlot?.posti_disponibili === 0 
                ? 'Questo slot è pieno. Vuoi aggiungerti alla lista d\'attesa?'
                : 'Conferma la tua prenotazione per questa lezione'
              }
            </DialogDescription>
          </DialogHeader>
          
          {selectedSlot && (
            <div className="py-4 space-y-4">
              <div className="flex items-center gap-3 p-4 bg-secondary/50 rounded-xl">
                {(() => {
                  const Icon = LESSON_ICONS[selectedSlot.tipo_lezione] || Activity;
                  return (
                    <div className={`p-3 rounded-lg ${LESSON_COLORS[selectedSlot.tipo_lezione]}`}>
                      <Icon className="w-6 h-6" />
                    </div>
                  );
                })()}
                <div>
                  <p className="font-medium">{selectedSlot.tipo_lezione_nome}</p>
                  <p className="text-sm text-muted-foreground">
                    {format(selectedDate, 'EEEE d MMMM yyyy', { locale: it })}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {selectedSlot.ora_inizio} - {selectedSlot.ora_fine}
                  </p>
                </div>
              </div>
            </div>
          )}
          
          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              variant="outline"
              onClick={() => setBookingDialog(false)}
              className="rounded-full"
            >
              Annulla
            </Button>
            {selectedSlot?.posti_disponibili === 0 ? (
              <Button
                onClick={handleAddToWaitlist}
                className="rounded-full"
                data-testid="confirm-waitlist-btn"
              >
                Aggiungi alla Lista
              </Button>
            ) : (
              <Button
                onClick={confirmBooking}
                className="rounded-full"
                data-testid="confirm-booking-btn"
              >
                Conferma Prenotazione
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Cancel Dialog */}
      <Dialog open={cancelDialog} onOpenChange={setCancelDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading">Cancella Prenotazione</DialogTitle>
            <DialogDescription>
              Sei sicuro di voler cancellare questa prenotazione?
            </DialogDescription>
          </DialogHeader>
          
          {selectedBooking && (
            <div className="py-4">
              <div className="p-4 bg-destructive/10 rounded-xl border border-destructive/20">
                <p className="font-medium">{selectedBooking.tipo_lezione_nome}</p>
                <p className="text-sm text-muted-foreground mt-1">
                  {format(parseISO(selectedBooking.data), 'EEEE d MMMM yyyy', { locale: it })}
                </p>
                <p className="text-sm text-muted-foreground">
                  {selectedBooking.ora_inizio} - {selectedBooking.ora_fine}
                </p>
              </div>
              
              <p className="text-sm text-muted-foreground mt-4">
                <strong>Nota:</strong> Se cancelli con meno di 12 ore di anticipo, 
                non potrai prenotare un recupero.
              </p>
            </div>
          )}
          
          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              variant="outline"
              onClick={() => setCancelDialog(false)}
              className="rounded-full"
            >
              Mantieni
            </Button>
            <Button
              variant="destructive"
              onClick={confirmCancel}
              className="rounded-full"
              data-testid="confirm-cancel-btn"
            >
              Cancella Prenotazione
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Extra Lesson Request Dialog */}
      <Dialog open={extraDialog} onOpenChange={setExtraDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading flex items-center gap-2">
              <CreditCard className="w-5 h-5 text-blue-600" />
              Richiedi Lezione Extra
            </DialogTitle>
            <DialogDescription>
              Hai raggiunto il limite di 3 lezioni settimanali. Puoi richiedere una lezione extra a pagamento.
            </DialogDescription>
          </DialogHeader>
          
          {selectedSlot && (
            <div className="py-4 space-y-4">
              <div className="flex items-center gap-3 p-4 bg-blue-50 rounded-xl border border-blue-200">
                {(() => {
                  const Icon = LESSON_ICONS[selectedSlot.tipo_lezione] || Activity;
                  return (
                    <div className={`p-3 rounded-lg ${LESSON_COLORS[selectedSlot.tipo_lezione]}`}>
                      <Icon className="w-6 h-6" />
                    </div>
                  );
                })()}
                <div>
                  <p className="font-medium">{selectedSlot.tipo_lezione_nome}</p>
                  <p className="text-sm text-muted-foreground">
                    {format(selectedDate, 'EEEE d MMMM yyyy', { locale: it })}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {selectedSlot.ora_inizio} - {selectedSlot.ora_fine}
                  </p>
                </div>
              </div>

              <div className="p-4 bg-orange-50 rounded-xl border border-orange-200">
                <div className="flex items-start gap-2">
                  <AlertCircle className="w-5 h-5 text-orange-600 flex-shrink-0 mt-0.5" />
                  <div className="text-sm text-orange-800">
                    <p className="font-medium">Lezione a pagamento</p>
                    <p>La palestra ti contatterà per confermare la prenotazione e il pagamento.</p>
                  </div>
                </div>
              </div>
            </div>
          )}
          
          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              variant="outline"
              onClick={() => setExtraDialog(false)}
              className="rounded-full"
            >
              Annulla
            </Button>
            <Button
              onClick={handleRequestExtra}
              className="rounded-full bg-blue-600 hover:bg-blue-700"
              data-testid="confirm-extra-btn"
            >
              <CreditCard className="w-4 h-4 mr-2" />
              Invia Richiesta
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Recovery Ticket Dialog */}
      <Dialog open={recuperoDialog} onOpenChange={setRecuperoDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading flex items-center gap-2">
              <Ticket className="w-5 h-5 text-green-600" />
              Usa Ticket di Recupero
            </DialogTitle>
            <DialogDescription>
              Hai raggiunto il limite settimanale, ma hai dei ticket di recupero disponibili!
            </DialogDescription>
          </DialogHeader>
          
          {selectedSlot && (
            <div className="py-4 space-y-4">
              <div className="flex items-center gap-3 p-4 bg-green-50 rounded-xl border border-green-200">
                {(() => {
                  const Icon = LESSON_ICONS[selectedSlot.tipo_lezione] || Activity;
                  return (
                    <div className={`p-3 rounded-lg ${LESSON_COLORS[selectedSlot.tipo_lezione]}`}>
                      <Icon className="w-6 h-6" />
                    </div>
                  );
                })()}
                <div>
                  <p className="font-medium">{selectedSlot.tipo_lezione_nome}</p>
                  <p className="text-sm text-muted-foreground">
                    {format(selectedDate, 'EEEE d MMMM yyyy', { locale: it })}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {selectedSlot.ora_inizio} - {selectedSlot.ora_fine}
                  </p>
                </div>
              </div>

              <div className="space-y-2">
                <p className="text-sm font-medium">Seleziona un ticket da utilizzare:</p>
                {ticketRecupero.filter(t => !t.utilizzato).map((ticket) => (
                  <button
                    key={ticket.id}
                    onClick={() => handleUseRecoveryTicket(ticket)}
                    className="w-full flex items-center justify-between p-3 bg-white rounded-lg border border-green-200 hover:bg-green-50 transition-colors"
                    data-testid={`use-ticket-${ticket.id}`}
                  >
                    <div className="flex items-center gap-3">
                      <div className="p-2 rounded-full bg-green-100">
                        <Gift className="w-4 h-4 text-green-600" />
                      </div>
                      <div className="text-left">
                        <p className="font-medium text-sm">{ticket.tipo_lezione_nome}</p>
                        <p className="text-xs text-muted-foreground">
                          Scade: {format(parseISO(ticket.data_scadenza), 'd MMM', { locale: it })}
                        </p>
                      </div>
                    </div>
                    <Badge className="bg-green-100 text-green-700">
                      Usa
                    </Badge>
                  </button>
                ))}
              </div>

              <div className="p-3 bg-blue-50 rounded-lg border border-blue-200">
                <p className="text-xs text-blue-700">
                  In alternativa, puoi <button 
                    onClick={() => { setRecuperoDialog(false); setExtraDialog(true); }}
                    className="underline font-medium"
                  >
                    richiedere una lezione extra a pagamento
                  </button>
                </p>
              </div>
            </div>
          )}
          
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setRecuperoDialog(false)}
              className="rounded-full"
            >
              Annulla
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Payment Method Dialog */}
      <Dialog open={paymentDialog} onOpenChange={setPaymentDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading flex items-center gap-2">
              <CreditCard className="w-5 h-5 text-green-600" />
              Scegli Metodo di Pagamento
            </DialogTitle>
            <DialogDescription>
              Seleziona come vuoi pagare la tua lezione extra.
            </DialogDescription>
          </DialogHeader>
          
          {selectedRichiestaForPayment && (
            <div className="py-4 space-y-4">
              <div className="p-4 bg-gray-50 rounded-xl">
                <p className="font-medium">{selectedRichiestaForPayment.tipo_lezione_nome}</p>
                <p className="text-sm text-muted-foreground">
                  {format(parseISO(selectedRichiestaForPayment.data), 'd MMMM yyyy', { locale: it })} alle {selectedRichiestaForPayment.ora_inizio}
                </p>
                <p className="text-lg font-bold text-green-600 mt-2">
                  €{settings?.extra_lesson_price || '15.00'}
                </p>
              </div>

              <div className="space-y-3">
                <Button
                  onClick={() => handlePayment(selectedRichiestaForPayment, 'stripe')}
                  disabled={paymentLoading}
                  className="w-full bg-[#635BFF] hover:bg-[#5851db] h-12"
                  data-testid="pay-stripe-btn"
                >
                  {paymentLoading ? (
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  ) : (
                    <CreditCard className="w-4 h-4 mr-2" />
                  )}
                  Paga con Carta (Stripe)
                </Button>
                
                <Button
                  onClick={() => handlePayment(selectedRichiestaForPayment, 'paypal')}
                  disabled={paymentLoading}
                  className="w-full bg-[#0070ba] hover:bg-[#003087] h-12"
                  data-testid="pay-paypal-btn"
                >
                  {paymentLoading ? (
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  ) : (
                    <svg className="w-4 h-4 mr-2" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M7.076 21.337H2.47a.641.641 0 0 1-.633-.74L4.944.901C5.026.382 5.474 0 5.998 0h7.46c2.57 0 4.578.543 5.69 1.81 1.01 1.15 1.304 2.42 1.012 4.287-.023.143-.047.288-.077.437-.983 5.05-4.349 6.797-8.647 6.797h-2.19c-.524 0-.968.382-1.05.9l-1.12 7.106zm14.146-14.42a3.35 3.35 0 0 0-.607-.541c-.013.076-.026.175-.041.254-.59 3.025-2.566 6.082-8.558 6.082h-2.19c-1.717 0-3.168 1.253-3.438 2.946L5.19 20.99H2.47a.641.641 0 0 1-.633-.74l.72-4.567h1.694c.524 0 .968-.382 1.05-.9l.788-4.993c.082-.518.526-.9 1.05-.9h2.19c4.298 0 7.664-1.747 8.647-6.797.026-.136.05-.271.071-.405.315-.032.623-.05.924-.05.893 0 1.653.134 2.257.46z"/>
                    </svg>
                  )}
                  Paga con PayPal
                </Button>

                <Button
                  onClick={() => handlePaymentCash(selectedRichiestaForPayment)}
                  disabled={paymentLoading}
                  className="w-full bg-green-600 hover:bg-green-700 h-12"
                  data-testid="pay-cash-btn"
                >
                  {paymentLoading ? (
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  ) : (
                    <Banknote className="w-4 h-4 mr-2" />
                  )}
                  Paga in Contanti
                </Button>
              </div>
            </div>
          )}
          
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setPaymentDialog(false)}
              className="rounded-full"
              disabled={paymentLoading}
            >
              Annulla
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Mobile Bottom Nav */}
      <nav className="fixed bottom-0 left-0 right-0 bg-white border-t border-border lg:hidden">
        <div className="flex justify-around items-center py-3 px-4">
          <button 
            className="flex flex-col items-center gap-1 text-primary"
            data-testid="nav-calendar"
          >
            <Calendar className="w-5 h-5" />
            <span className="text-xs">Calendario</span>
          </button>
          <button 
            className="flex flex-col items-center gap-1 text-muted-foreground"
            onClick={handleLogout}
            data-testid="nav-logout"
          >
            <LogOut className="w-5 h-5" />
            <span className="text-xs">Esci</span>
          </button>
        </div>
      </nav>
    </div>
  );
}
