import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui/dialog';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Switch } from '@/components/ui/switch';
import { Checkbox } from '@/components/ui/checkbox';
import { toast } from 'sonner';
import { 
  getClienti, 
  createCliente, 
  updateCliente, 
  deleteCliente,
  regeneratePin,
  getPrenotazioni,
  adminCancelPrenotazione,
  getListaAttesa,
  removeFromListaAttesa,
  getStats,
  getSettings,
  updateSettings,
  uploadLogo,
  deleteLogo,
  verifyAdminToken,
  getAgenda,
  getRichiesteExtra,
  approvaRichiestaExtra,
  rifiutaRichiestaExtra,
  markRichiestaAsPaid,
  getClientiInScadenza,
  rinnovaAbbonamento,
  getLessonSchedule,
  updateLessonSchedule,
  getLessonTypes,
  getLessonTimeslots,
  updateLessonDayTimeslots,
  deleteLessonDayTimeslots,
  getBlocchi,
  createBlocco,
  deleteBlocco
} from '@/lib/api';
import { 
  Users, 
  Calendar, 
  Clock, 
  LogOut, 
  Plus, 
  Trash2, 
  Edit, 
  RefreshCw,
  Settings,
  Activity,
  UserCheck,
  ListOrdered,
  Menu,
  X,
  Copy,
  BarChart3,
  CalendarDays,
  Upload,
  CreditCard,
  Check,
  XCircle,
  ChevronLeft,
  ChevronRight,
  Phone,
  AlertTriangle,
  CalendarCheck,
  Banknote,
  Ban,
  CalendarOff
} from 'lucide-react';
import { format, parseISO, addDays } from 'date-fns';
import { it } from 'date-fns/locale';

const LESSON_COLORS = {
  pilates_macchinari: 'bg-emerald-100 text-emerald-700',
  pilates_tappetino: 'bg-teal-100 text-teal-700',
  fitness: 'bg-orange-100 text-orange-700',
  yoga: 'bg-purple-100 text-purple-700'
};

export default function AdminDashboard() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('dashboard');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  
  // Data states
  const [stats, setStats] = useState({});
  const [clienti, setClienti] = useState([]);
  const [prenotazioni, setPrenotazioni] = useState([]);
  const [listaAttesa, setListaAttesa] = useState([]);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [agenda, setAgenda] = useState(null);
  const [agendaDate, setAgendaDate] = useState(format(new Date(), 'yyyy-MM-dd'));
  const [richiesteExtra, setRichiesteExtra] = useState([]);
  const [clientiInScadenza, setClientiInScadenza] = useState([]);
  const [lessonSchedule, setLessonSchedule] = useState({
    pilates_macchinari: [0, 1, 2, 3, 4],
    pilates_tappetino: [0, 2],
    fitness: [1, 3],
    yoga: [2, 4]
  });
  const [lessonTypes, setLessonTypes] = useState([]);
  const [lessonTimeslots, setLessonTimeslots] = useState({});
  const [expandedLesson, setExpandedLesson] = useState(null);
  const [editingTimeslot, setEditingTimeslot] = useState(null); // {lessonType, day}
  const [newTimeslot, setNewTimeslot] = useState('');
  
  // Dialog states
  const [clienteDialog, setClienteDialog] = useState(false);
  const [deleteDialog, setDeleteDialog] = useState(false);
  const [selectedCliente, setSelectedCliente] = useState(null);
  const [editMode, setEditMode] = useState(false);
  
  // Form states
  const [clienteForm, setClienteForm] = useState({
    nome: '',
    cognome: '',
    email: '',
    telefono: '',
    data_inizio_abbonamento: format(new Date(), 'yyyy-MM-dd'),
    data_certificato_medico: format(new Date(), 'yyyy-MM-dd')
  });
  const [settingsForm, setSettingsForm] = useState({
    gym_name: '',
    logo_url: '',
    address: '',
    phone: '',
    email: '',
    extra_lesson_price: ''
  });
  const [logoFile, setLogoFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  
  // Blocchi state
  const [blocchi, setBlocchi] = useState([]);
  const [bloccoDialog, setBloccoDialog] = useState(false);
  const [bloccoForm, setBloccoForm] = useState({
    data: format(new Date(), 'yyyy-MM-dd'),
    tutto_il_giorno: true,
    ora_inizio: '08:00',
    ora_fine: '20:00',
    servizi: ['all'],
    motivo: ''
  });

  useEffect(() => {
    const token = localStorage.getItem('adminToken');
    if (!token) {
      navigate('/admin');
      return;
    }
    
    verifyAdminToken(token).catch(() => {
      localStorage.removeItem('adminToken');
      localStorage.removeItem('adminId');
      navigate('/admin');
    });
  }, [navigate]);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [statsData, clientiData, prenotazioniData, listaAttesaData, settingsData, richiesteData, scadenzeData, scheduleData, typesData, timeslotsData, blocchiData] = await Promise.all([
        getStats(),
        getClienti(),
        getPrenotazioni(),
        getListaAttesa(),
        getSettings(),
        getRichiesteExtra(),
        getClientiInScadenza(3),
        getLessonSchedule(),
        getLessonTypes(),
        getLessonTimeslots(),
        getBlocchi()
      ]);
      
      setStats(statsData);
      setClienti(clientiData);
      setPrenotazioni(prenotazioniData);
      setListaAttesa(listaAttesaData);
      setSettings(settingsData);
      setRichiesteExtra(richiesteData);
      setClientiInScadenza(scadenzeData.clienti || []);
      setLessonSchedule(scheduleData);
      setLessonTypes(typesData);
      setLessonTimeslots(timeslotsData);
      setBlocchi(blocchiData);
      setSettingsForm({
        gym_name: settingsData.gym_name || '',
        logo_url: settingsData.logo_url || '',
        address: settingsData.address || '',
        phone: settingsData.phone || '',
        email: settingsData.email || '',
        extra_lesson_price: settingsData.extra_lesson_price || ''
      });
    } catch (error) {
      console.error('Error loading data:', error);
      toast.error('Errore nel caricamento dei dati');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadAgenda = useCallback(async () => {
    try {
      const agendaData = await getAgenda(agendaDate);
      setAgenda(agendaData);
    } catch (error) {
      console.error('Error loading agenda:', error);
    }
  }, [agendaDate]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (activeTab === 'agenda') {
      loadAgenda();
    }
  }, [activeTab, agendaDate, loadAgenda]);

  const handleLogout = () => {
    localStorage.removeItem('adminToken');
    localStorage.removeItem('adminId');
    navigate('/admin');
  };

  const openClienteDialog = (cliente = null) => {
    if (cliente) {
      setEditMode(true);
      setSelectedCliente(cliente);
      setClienteForm({
        nome: cliente.nome,
        cognome: cliente.cognome,
        email: cliente.email,
        telefono: cliente.telefono,
        data_inizio_abbonamento: cliente.data_inizio_abbonamento || format(new Date(), 'yyyy-MM-dd'),
        data_certificato_medico: cliente.data_certificato_medico || format(new Date(), 'yyyy-MM-dd')
      });
    } else {
      setEditMode(false);
      setSelectedCliente(null);
      setClienteForm({ 
        nome: '', 
        cognome: '', 
        email: '', 
        telefono: '',
        data_inizio_abbonamento: format(new Date(), 'yyyy-MM-dd'),
        data_certificato_medico: format(new Date(), 'yyyy-MM-dd')
      });
    }
    setClienteDialog(true);
  };

  const handleSaveCliente = async () => {
    try {
      if (editMode && selectedCliente) {
        await updateCliente(selectedCliente.id, clienteForm);
        toast.success('Cliente aggiornato');
      } else {
        const newCliente = await createCliente(clienteForm);
        toast.success(`Cliente creato! PIN: ${newCliente.pin}`);
      }
      setClienteDialog(false);
      loadData();
    } catch (error) {
      console.error('Error saving cliente:', error);
      toast.error(error.response?.data?.detail || 'Errore nel salvataggio');
    }
  };

  const handleDeleteCliente = async () => {
    if (!selectedCliente) return;
    
    try {
      await deleteCliente(selectedCliente.id);
      toast.success('Cliente eliminato');
      setDeleteDialog(false);
      setSelectedCliente(null);
      loadData();
    } catch (error) {
      console.error('Error deleting cliente:', error);
      toast.error(error.response?.data?.detail || 'Errore nell\'eliminazione');
    }
  };

  const handleRegeneratePin = async (clienteId) => {
    try {
      const result = await regeneratePin(clienteId);
      toast.success(`Nuovo PIN: ${result.pin}`);
      loadData();
    } catch (error) {
      console.error('Error regenerating PIN:', error);
      toast.error('Errore nella rigenerazione del PIN');
    }
  };

  const handleCancelPrenotazione = async (prenotazioneId) => {
    try {
      await adminCancelPrenotazione(prenotazioneId);
      toast.success('Prenotazione cancellata');
      loadData();
      loadAgenda();
    } catch (error) {
      console.error('Error canceling prenotazione:', error);
      toast.error('Errore nella cancellazione');
    }
  };

  const handleRemoveFromWaitlist = async (entryId) => {
    try {
      await removeFromListaAttesa(entryId);
      toast.success('Rimosso dalla lista d\'attesa');
      loadData();
    } catch (error) {
      console.error('Error removing from waitlist:', error);
      toast.error('Errore nella rimozione');
    }
  };

  const handleSaveSettings = async () => {
    try {
      await updateSettings(settingsForm);
      toast.success('Impostazioni salvate');
      loadData();
    } catch (error) {
      console.error('Error saving settings:', error);
      toast.error('Errore nel salvataggio delle impostazioni');
    }
  };

  const handleLogoUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    
    setUploading(true);
    try {
      const result = await uploadLogo(file);
      toast.success('Logo caricato!');
      loadData();
    } catch (error) {
      console.error('Error uploading logo:', error);
      toast.error(error.response?.data?.detail || 'Errore nel caricamento del logo');
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteLogo = async () => {
    try {
      await deleteLogo();
      toast.success('Logo rimosso');
      loadData();
    } catch (error) {
      console.error('Error deleting logo:', error);
      toast.error('Errore nella rimozione del logo');
    }
  };

  const handleScheduleChange = (lessonType, day, checked) => {
    setLessonSchedule(prev => {
      const currentDays = prev[lessonType] || [];
      let newDays;
      if (checked) {
        newDays = [...currentDays, day].sort((a, b) => a - b);
      } else {
        newDays = currentDays.filter(d => d !== day);
      }
      return { ...prev, [lessonType]: newDays };
    });
  };

  const handleSaveSchedule = async () => {
    try {
      await updateLessonSchedule(lessonSchedule);
      toast.success('Calendario lezioni salvato!');
      loadData();
    } catch (error) {
      console.error('Error saving schedule:', error);
      toast.error('Errore nel salvataggio del calendario');
    }
  };

  const handleAddTimeslot = async (lessonType, day) => {
    if (!newTimeslot) return;
    
    // Validate format
    const timeRegex = /^([0-1]?[0-9]|2[0-3]):([0-5][0-9])$/;
    if (!timeRegex.test(newTimeslot)) {
      toast.error('Formato orario non valido. Usa HH:MM (es. 08:30)');
      return;
    }
    
    // Format time with leading zero
    const [hours, minutes] = newTimeslot.split(':');
    const formattedTime = `${hours.padStart(2, '0')}:${minutes}`;
    
    // Get current times for this day
    const currentTimes = lessonTimeslots[lessonType]?.[day] || [];
    
    if (currentTimes.includes(formattedTime)) {
      toast.error('Questa fascia oraria esiste già');
      return;
    }
    
    const newTimes = [...currentTimes, formattedTime].sort();
    
    try {
      await updateLessonDayTimeslots(lessonType, day, newTimes);
      toast.success('Fascia oraria aggiunta!');
      setNewTimeslot('');
      setEditingTimeslot(null);
      loadData();
    } catch (error) {
      console.error('Error adding timeslot:', error);
      toast.error('Errore nell\'aggiunta della fascia oraria');
    }
  };

  const handleRemoveTimeslot = async (lessonType, day, time) => {
    const currentTimes = lessonTimeslots[lessonType]?.[day] || [];
    const newTimes = currentTimes.filter(t => t !== time);
    
    try {
      if (newTimes.length === 0) {
        await deleteLessonDayTimeslots(lessonType, day);
      } else {
        await updateLessonDayTimeslots(lessonType, day, newTimes);
      }
      toast.success('Fascia oraria rimossa!');
      loadData();
    } catch (error) {
      console.error('Error removing timeslot:', error);
      toast.error('Errore nella rimozione della fascia oraria');
    }
  };

  const handleClearDayTimeslots = async (lessonType, day) => {
    try {
      await deleteLessonDayTimeslots(lessonType, day);
      toast.success('Fasce orarie personalizzate rimosse. Verranno usati gli orari predefiniti.');
      loadData();
    } catch (error) {
      console.error('Error clearing timeslots:', error);
      toast.error('Errore nella rimozione delle fasce orarie');
    }
  };

  const calculateEndTime = (startTime) => {
    const [hours, minutes] = startTime.split(':').map(Number);
    const endMinutes = minutes;
    const endHours = hours + 1;
    return `${String(endHours).padStart(2, '0')}:${String(endMinutes).padStart(2, '0')}`;
  };

  const handleToggleAbbonamento = async (cliente) => {
    try {
      await updateCliente(cliente.id, { abbonamento_attivo: !cliente.abbonamento_attivo });
      toast.success(cliente.abbonamento_attivo ? 'Abbonamento disattivato' : 'Abbonamento attivato');
      loadData();
    } catch (error) {
      console.error('Error toggling abbonamento:', error);
      toast.error('Errore nell\'aggiornamento');
    }
  };

  const handleRinnovaAbbonamento = async (clienteId) => {
    try {
      const result = await rinnovaAbbonamento(clienteId);
      toast.success(`Abbonamento rinnovato! Nuova scadenza: ${format(parseISO(result.nuova_scadenza), 'd MMM yyyy', { locale: it })}`);
      loadData();
    } catch (error) {
      console.error('Error renewing subscription:', error);
      toast.error(error.response?.data?.detail || 'Errore nel rinnovo');
    }
  };

  const handleApprovaRichiesta = async (richiestaId) => {
    try {
      await approvaRichiestaExtra(richiestaId);
      toast.success('Richiesta approvata! Prenotazione creata.');
      loadData();
    } catch (error) {
      console.error('Error approving request:', error);
      toast.error(error.response?.data?.detail || 'Errore nell\'approvazione');
    }
  };

  const handleRifiutaRichiesta = async (richiestaId) => {
    try {
      await rifiutaRichiestaExtra(richiestaId);
      toast.success('Richiesta rifiutata');
      loadData();
    } catch (error) {
      console.error('Error rejecting request:', error);
      toast.error('Errore nel rifiuto');
    }
  };

  const handleMarkAsPaid = async (richiestaId) => {
    try {
      await markRichiestaAsPaid(richiestaId);
      toast.success('Lezione marcata come pagata (contanti)');
      loadData();
    } catch (error) {
      console.error('Error marking as paid:', error);
      toast.error('Errore nel marcare come pagata');
    }
  };

  // Blocchi handlers
  const handleCreateBlocco = async () => {
    try {
      await createBlocco(bloccoForm);
      toast.success('Blocco creato con successo!');
      setBloccoDialog(false);
      setBloccoForm({
        data: format(new Date(), 'yyyy-MM-dd'),
        tutto_il_giorno: true,
        ora_inizio: '08:00',
        ora_fine: '20:00',
        servizi: ['all'],
        motivo: ''
      });
      loadData();
    } catch (error) {
      console.error('Error creating blocco:', error);
      toast.error('Errore nella creazione del blocco');
    }
  };

  const handleDeleteBlocco = async (bloccoId) => {
    try {
      await deleteBlocco(bloccoId);
      toast.success('Blocco eliminato');
      loadData();
    } catch (error) {
      console.error('Error deleting blocco:', error);
      toast.error('Errore nell\'eliminazione del blocco');
    }
  };

  const copyPin = (pin) => {
    navigator.clipboard.writeText(pin);
    toast.success('PIN copiato!');
  };

  const menuItems = [
    { id: 'dashboard', label: 'Dashboard', icon: BarChart3 },
    { id: 'agenda', label: 'Agenda Giornaliera', icon: CalendarDays },
    { id: 'clienti', label: 'Abbonati', icon: Users },
    { id: 'prenotazioni', label: 'Prenotazioni', icon: Calendar },
    { id: 'richieste-extra', label: 'Richieste Extra', icon: CreditCard },
    { id: 'lista-attesa', label: 'Lista Attesa', icon: ListOrdered },
    { id: 'blocchi', label: 'Blocchi Calendario', icon: CalendarOff },
    { id: 'impostazioni', label: 'Impostazioni', icon: Settings }
  ];

  const logoSrc = settings?.logo_base64 || settings?.logo_url;

  return (
    <div className="min-h-screen bg-background">
      {/* Mobile Header */}
      <header className="lg:hidden sticky top-0 z-50 bg-white border-b border-border">
        <div className="flex items-center justify-between px-4 py-3">
          <Button
            variant="ghost"
            size="icon"
            data-testid="toggle-sidebar"
            onClick={() => setSidebarOpen(!sidebarOpen)}
          >
            {sidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </Button>
          <span className="font-heading text-lg">{settings?.gym_name || 'Admin'}</span>
          <Button
            variant="ghost"
            size="icon"
            data-testid="mobile-logout"
            onClick={handleLogout}
          >
            <LogOut className="w-5 h-5" />
          </Button>
        </div>
      </header>

      {/* Sidebar */}
      <aside className={`
        fixed inset-y-0 left-0 z-40 w-64 bg-white border-r border-border
        transform transition-transform duration-300 ease-in-out
        lg:translate-x-0
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
      `}>
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div className="p-6 border-b border-border">
            <div className="flex items-center gap-3">
              {logoSrc ? (
                <img 
                  src={logoSrc} 
                  alt={settings?.gym_name} 
                  className="h-10 w-auto object-contain"
                />
              ) : (
                <div className="w-10 h-10 rounded-full bg-primary flex items-center justify-center">
                  <Activity className="w-5 h-5 text-primary-foreground" />
                </div>
              )}
              <span className="font-heading text-lg">{settings?.gym_name || 'PilatesFlow'}</span>
            </div>
          </div>

          {/* Navigation */}
          <nav className="flex-1 p-4 space-y-1 overflow-y-auto">
            {menuItems.map((item) => (
              <button
                key={item.id}
                data-testid={`nav-${item.id}`}
                onClick={() => {
                  setActiveTab(item.id);
                  setSidebarOpen(false);
                }}
                className={`
                  w-full flex items-center gap-3 px-4 py-3 rounded-xl text-left
                  transition-colors duration-200
                  ${activeTab === item.id 
                    ? 'bg-primary text-primary-foreground' 
                    : 'hover:bg-secondary text-foreground'
                  }
                `}
              >
                <item.icon className="w-5 h-5" />
                {item.label}
                {item.id === 'richieste-extra' && stats.richieste_extra_pending > 0 && (
                  <Badge className="ml-auto bg-orange-500">{stats.richieste_extra_pending}</Badge>
                )}
              </button>
            ))}
          </nav>

          {/* Logout */}
          <div className="p-4 border-t border-border">
            <Button
              variant="ghost"
              data-testid="logout-btn"
              onClick={handleLogout}
              className="w-full justify-start gap-3"
            >
              <LogOut className="w-5 h-5" />
              Esci
            </Button>
          </div>
        </div>
      </aside>

      {/* Overlay */}
      {sidebarOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main Content */}
      <main className="lg:ml-64 min-h-screen">
        <div className="container mx-auto px-4 py-6 lg:py-8">
          {loading ? (
            <div className="flex justify-center py-20">
              <div className="spinner" />
            </div>
          ) : (
            <>
              {/* Dashboard Tab */}
              {activeTab === 'dashboard' && (
                <div className="space-y-6 animate-fade-in">
                  <h1 className="font-heading text-2xl lg:text-3xl">Dashboard</h1>
                  
                  {/* Stats Grid */}
                  <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                    <Card className="border-0 shadow-sm">
                      <CardContent className="p-6">
                        <div className="flex items-center gap-4">
                          <div className="p-3 rounded-xl bg-primary/10">
                            <Users className="w-6 h-6 text-primary" />
                          </div>
                          <div>
                            <p className="text-3xl font-heading">{stats.total_clienti || 0}</p>
                            <p className="text-sm text-muted-foreground">Abbonati</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                    
                    <Card className="border-0 shadow-sm">
                      <CardContent className="p-6">
                        <div className="flex items-center gap-4">
                          <div className="p-3 rounded-xl bg-green-100">
                            <UserCheck className="w-6 h-6 text-green-600" />
                          </div>
                          <div>
                            <p className="text-3xl font-heading">{stats.clienti_attivi || 0}</p>
                            <p className="text-sm text-muted-foreground">Attivi</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                    
                    <Card className="border-0 shadow-sm">
                      <CardContent className="p-6">
                        <div className="flex items-center gap-4">
                          <div className="p-3 rounded-xl bg-blue-100">
                            <Calendar className="w-6 h-6 text-blue-600" />
                          </div>
                          <div>
                            <p className="text-3xl font-heading">{stats.prenotazioni_oggi || 0}</p>
                            <p className="text-sm text-muted-foreground">Oggi</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                    
                    <Card className="border-0 shadow-sm">
                      <CardContent className="p-6">
                        <div className="flex items-center gap-4">
                          <div className="p-3 rounded-xl bg-orange-100">
                            <CreditCard className="w-6 h-6 text-orange-600" />
                          </div>
                          <div>
                            <p className="text-3xl font-heading">{stats.richieste_extra_pending || 0}</p>
                            <p className="text-sm text-muted-foreground">Richieste Extra</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                    
                    <Card className="border-0 shadow-sm">
                      <CardContent className="p-6">
                        <div className="flex items-center gap-4">
                          <div className="p-3 rounded-xl bg-purple-100">
                            <ListOrdered className="w-6 h-6 text-purple-600" />
                          </div>
                          <div>
                            <p className="text-3xl font-heading">{stats.lista_attesa || 0}</p>
                            <p className="text-sm text-muted-foreground">In Attesa</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  </div>

                  {/* Quick Actions */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <Card className="border-0 shadow-sm cursor-pointer hover:shadow-md transition-shadow" onClick={() => setActiveTab('agenda')}>
                      <CardContent className="p-6">
                        <div className="flex items-center gap-4">
                          <CalendarDays className="w-8 h-8 text-primary" />
                          <div>
                            <p className="font-medium">Agenda di Oggi</p>
                            <p className="text-sm text-muted-foreground">{stats.prenotazioni_oggi || 0} appuntamenti</p>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                    
                    {stats.richieste_extra_pending > 0 && (
                      <Card className="border-0 shadow-sm cursor-pointer hover:shadow-md transition-shadow border-l-4 border-l-orange-500" onClick={() => setActiveTab('richieste-extra')}>
                        <CardContent className="p-6">
                          <div className="flex items-center gap-4">
                            <CreditCard className="w-8 h-8 text-orange-500" />
                            <div>
                              <p className="font-medium">Richieste da Approvare</p>
                              <p className="text-sm text-muted-foreground">{stats.richieste_extra_pending} richieste in attesa</p>
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    )}
                  </div>

                  {/* Alert Clienti in Scadenza */}
                  {clientiInScadenza.length > 0 && (
                    <Card className="border-0 shadow-sm border-l-4 border-l-red-500 bg-red-50/50">
                      <CardHeader className="pb-2">
                        <CardTitle className="font-heading text-lg flex items-center gap-2 text-red-700">
                          <AlertTriangle className="w-5 h-5" />
                          Abbonamenti in Scadenza (3 giorni)
                        </CardTitle>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-2">
                          {clientiInScadenza.map((c) => (
                            <div key={c.id} className="flex items-center justify-between p-3 bg-white rounded-lg">
                              <div>
                                <p className="font-medium">{c.nome} {c.cognome}</p>
                                <p className="text-sm text-muted-foreground">{c.email} • {c.telefono}</p>
                              </div>
                              <div className="flex items-center gap-2">
                                <Badge className="bg-red-100 text-red-700">
                                  Scade il {format(parseISO(c.prossima_scadenza_mensile), 'd MMM', { locale: it })}
                                </Badge>
                                <Button 
                                  size="sm"
                                  onClick={() => handleRinnovaAbbonamento(c.id)}
                                  className="bg-green-600 hover:bg-green-700"
                                >
                                  <CalendarCheck className="w-4 h-4 mr-1" />
                                  Rinnova
                                </Button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </CardContent>
                    </Card>
                  )}
                </div>
              )}

              {/* Agenda Tab */}
              {activeTab === 'agenda' && (
                <div className="space-y-6 animate-fade-in">
                  <div className="flex items-center justify-between">
                    <h1 className="font-heading text-2xl lg:text-3xl">Agenda Giornaliera</h1>
                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="icon"
                        onClick={() => setAgendaDate(format(addDays(parseISO(agendaDate), -1), 'yyyy-MM-dd'))}
                      >
                        <ChevronLeft className="w-4 h-4" />
                      </Button>
                      <Input
                        type="date"
                        value={agendaDate}
                        onChange={(e) => setAgendaDate(e.target.value)}
                        className="w-auto"
                      />
                      <Button
                        variant="outline"
                        size="icon"
                        onClick={() => setAgendaDate(format(addDays(parseISO(agendaDate), 1), 'yyyy-MM-dd'))}
                      >
                        <ChevronRight className="w-4 h-4" />
                      </Button>
                    </div>
                  </div>

                  <Card className="border-0 shadow-sm">
                    <CardHeader>
                      <CardTitle className="font-heading flex items-center gap-2">
                        <CalendarDays className="w-5 h-5 text-primary" />
                        {format(parseISO(agendaDate), 'EEEE d MMMM yyyy', { locale: it })}
                        <Badge variant="outline" className="ml-2">{agenda?.totale || 0} appuntamenti</Badge>
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      {!agenda || agenda.appuntamenti.length === 0 ? (
                        <div className="text-center py-12 text-muted-foreground">
                          <CalendarDays className="w-12 h-12 mx-auto mb-4 opacity-30" />
                          <p>Nessun appuntamento per questo giorno</p>
                        </div>
                      ) : (
                        <div className="space-y-3">
                          {agenda.appuntamenti.map((app, index) => (
                            <div 
                              key={app.id}
                              className="flex items-center gap-4 p-4 bg-secondary/30 rounded-xl hover:bg-secondary/50 transition-colors"
                            >
                              <div className="text-center min-w-[80px]">
                                <p className="text-lg font-bold text-primary">{app.ora_inizio}</p>
                                <p className="text-xs text-muted-foreground">{app.ora_fine}</p>
                              </div>
                              <div className="flex-1">
                                <p className="font-medium">{app.cliente_nome}</p>
                                <div className="flex items-center gap-2 mt-1">
                                  <Badge className={LESSON_COLORS[app.tipo_lezione]}>
                                    {app.tipo_lezione_nome}
                                  </Badge>
                                  {app.cliente_telefono && (
                                    <span className="text-xs text-muted-foreground flex items-center gap-1">
                                      <Phone className="w-3 h-3" />
                                      {app.cliente_telefono}
                                    </span>
                                  )}
                                </div>
                              </div>
                              <Button
                                variant="ghost"
                                size="icon"
                                className="text-destructive hover:text-destructive"
                                onClick={() => handleCancelPrenotazione(app.id)}
                              >
                                <Trash2 className="w-4 h-4" />
                              </Button>
                            </div>
                          ))}
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Clienti Tab */}
              {activeTab === 'clienti' && (
                <div className="space-y-6 animate-fade-in">
                  <div className="flex items-center justify-between">
                    <h1 className="font-heading text-2xl lg:text-3xl">Gestione Abbonati</h1>
                    <Button
                      data-testid="add-cliente-btn"
                      onClick={() => openClienteDialog()}
                      className="rounded-full"
                    >
                      <Plus className="w-4 h-4 mr-2" />
                      Nuovo Abbonato
                    </Button>
                  </div>

                  <Card className="border-0 shadow-sm overflow-hidden">
                    <CardContent className="p-0">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Nome</TableHead>
                            <TableHead className="hidden md:table-cell">Contatti</TableHead>
                            <TableHead>PIN</TableHead>
                            <TableHead>Scadenza Abb.</TableHead>
                            <TableHead className="hidden lg:table-cell">Certificato</TableHead>
                            <TableHead>Stato</TableHead>
                            <TableHead className="text-right">Azioni</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {clienti.map((cliente) => (
                            <TableRow key={cliente.id}>
                              <TableCell className="font-medium">
                                {cliente.nome} {cliente.cognome}
                              </TableCell>
                              <TableCell className="hidden md:table-cell">
                                <div>
                                  <p className="text-sm">{cliente.email}</p>
                                  <p className="text-xs text-muted-foreground">{cliente.telefono}</p>
                                </div>
                              </TableCell>
                              <TableCell>
                                <div className="flex items-center gap-2">
                                  <code className="text-sm bg-secondary px-2 py-1 rounded">
                                    {cliente.pin}
                                  </code>
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-8 w-8"
                                    onClick={() => copyPin(cliente.pin)}
                                  >
                                    <Copy className="w-3 h-3" />
                                  </Button>
                                </div>
                              </TableCell>
                              <TableCell>
                                {cliente.prossima_scadenza_mensile ? (
                                  <div className="flex items-center gap-2">
                                    <Badge 
                                      className={
                                        cliente.giorni_alla_scadenza <= 3 
                                          ? 'bg-red-100 text-red-700' 
                                          : cliente.giorni_alla_scadenza <= 7
                                          ? 'bg-orange-100 text-orange-700'
                                          : 'bg-green-100 text-green-700'
                                      }
                                    >
                                      {format(parseISO(cliente.prossima_scadenza_mensile), 'd MMM', { locale: it })}
                                    </Badge>
                                    {cliente.giorni_alla_scadenza <= 7 && (
                                      <Button 
                                        size="sm" 
                                        variant="ghost"
                                        className="h-6 text-xs"
                                        onClick={() => handleRinnovaAbbonamento(cliente.id)}
                                      >
                                        <CalendarCheck className="w-3 h-3 mr-1" />
                                        Rinnova
                                      </Button>
                                    )}
                                  </div>
                                ) : (
                                  <span className="text-muted-foreground text-sm">-</span>
                                )}
                              </TableCell>
                              <TableCell className="hidden lg:table-cell">
                                {cliente.data_certificato_medico ? (
                                  (() => {
                                    const certDate = parseISO(cliente.data_certificato_medico);
                                    const expiryDate = addDays(certDate, 365);
                                    const daysToExpiry = Math.ceil((expiryDate - new Date()) / (1000 * 60 * 60 * 24));
                                    return (
                                      <Badge 
                                        className={
                                          daysToExpiry <= 7 
                                            ? 'bg-red-100 text-red-700' 
                                            : daysToExpiry <= 30
                                            ? 'bg-orange-100 text-orange-700'
                                            : 'bg-green-100 text-green-700'
                                        }
                                      >
                                        {format(expiryDate, 'd MMM yy', { locale: it })}
                                      </Badge>
                                    );
                                  })()
                                ) : (
                                  <Badge variant="outline" className="text-muted-foreground">
                                    Non inserito
                                  </Badge>
                                )}
                              </TableCell>
                              <TableCell>
                                <Switch
                                  checked={cliente.abbonamento_attivo}
                                  onCheckedChange={() => handleToggleAbbonamento(cliente)}
                                  data-testid={`toggle-abbonamento-${cliente.id}`}
                                />
                              </TableCell>
                              <TableCell className="text-right">
                                <div className="flex items-center justify-end gap-1">
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-8 w-8"
                                    data-testid={`regenerate-pin-${cliente.id}`}
                                    onClick={() => handleRegeneratePin(cliente.id)}
                                  >
                                    <RefreshCw className="w-4 h-4" />
                                  </Button>
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-8 w-8"
                                    data-testid={`edit-cliente-${cliente.id}`}
                                    onClick={() => openClienteDialog(cliente)}
                                  >
                                    <Edit className="w-4 h-4" />
                                  </Button>
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-8 w-8 text-destructive hover:text-destructive"
                                    data-testid={`delete-cliente-${cliente.id}`}
                                    onClick={() => {
                                      setSelectedCliente(cliente);
                                      setDeleteDialog(true);
                                    }}
                                  >
                                    <Trash2 className="w-4 h-4" />
                                  </Button>
                                </div>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                      
                      {clienti.length === 0 && (
                        <div className="text-center py-12 text-muted-foreground">
                          <Users className="w-12 h-12 mx-auto mb-4 opacity-30" />
                          <p>Nessun abbonato registrato</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Prenotazioni Tab */}
              {activeTab === 'prenotazioni' && (
                <div className="space-y-6 animate-fade-in">
                  <h1 className="font-heading text-2xl lg:text-3xl">Prenotazioni</h1>

                  <Card className="border-0 shadow-sm overflow-hidden">
                    <CardContent className="p-0">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Cliente</TableHead>
                            <TableHead>Lezione</TableHead>
                            <TableHead>Data</TableHead>
                            <TableHead className="hidden sm:table-cell">Orario</TableHead>
                            <TableHead>Stato</TableHead>
                            <TableHead className="text-right">Azioni</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {prenotazioni.map((p) => (
                            <TableRow key={p.id}>
                              <TableCell className="font-medium">{p.cliente_nome}</TableCell>
                              <TableCell>
                                <Badge className={LESSON_COLORS[p.tipo_lezione]}>{p.tipo_lezione_nome}</Badge>
                              </TableCell>
                              <TableCell>
                                {format(parseISO(p.data), 'd MMM yyyy', { locale: it })}
                              </TableCell>
                              <TableCell className="hidden sm:table-cell">
                                {p.ora_inizio} - {p.ora_fine}
                              </TableCell>
                              <TableCell>
                                <Badge 
                                  variant={p.stato === 'confermata' ? 'default' : 'secondary'}
                                  className={p.stato === 'confermata' ? 'bg-green-100 text-green-700' : ''}
                                >
                                  {p.stato}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-right">
                                <Button
                                  variant="ghost"
                                  size="icon"
                                  className="h-8 w-8 text-destructive hover:text-destructive"
                                  data-testid={`cancel-prenotazione-${p.id}`}
                                  onClick={() => handleCancelPrenotazione(p.id)}
                                >
                                  <Trash2 className="w-4 h-4" />
                                </Button>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                      
                      {prenotazioni.length === 0 && (
                        <div className="text-center py-12 text-muted-foreground">
                          <Calendar className="w-12 h-12 mx-auto mb-4 opacity-30" />
                          <p>Nessuna prenotazione</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Richieste Extra Tab */}
              {activeTab === 'richieste-extra' && (
                <div className="space-y-6 animate-fade-in">
                  <h1 className="font-heading text-2xl lg:text-3xl">Richieste Lezione Extra</h1>
                  <p className="text-muted-foreground">
                    Gestisci le richieste di lezioni extra a pagamento (4a lezione settimanale)
                  </p>

                  <Card className="border-0 shadow-sm overflow-hidden">
                    <CardContent className="p-0">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Cliente</TableHead>
                            <TableHead>Lezione</TableHead>
                            <TableHead>Data</TableHead>
                            <TableHead className="hidden sm:table-cell">Orario</TableHead>
                            <TableHead>Stato</TableHead>
                            <TableHead className="text-right">Azioni</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {richiesteExtra.map((r) => (
                            <TableRow key={r.id}>
                              <TableCell>
                                <div>
                                  <p className="font-medium">{r.cliente_nome}</p>
                                  <p className="text-xs text-muted-foreground">{r.cliente_telefono}</p>
                                </div>
                              </TableCell>
                              <TableCell>
                                <Badge className={LESSON_COLORS[r.tipo_lezione]}>{r.tipo_lezione_nome}</Badge>
                              </TableCell>
                              <TableCell>
                                {format(parseISO(r.data), 'd MMM yyyy', { locale: it })}
                              </TableCell>
                              <TableCell className="hidden sm:table-cell">
                                {r.ora_inizio} - {r.ora_fine}
                              </TableCell>
                              <TableCell>
                                <Badge 
                                  variant={r.stato === 'in_attesa' ? 'default' : 'secondary'}
                                  className={
                                    r.stato === 'in_attesa' ? 'bg-orange-100 text-orange-700' :
                                    r.stato === 'approvata' ? 'bg-blue-100 text-blue-700' :
                                    r.stato === 'pagata' ? 'bg-green-100 text-green-700' :
                                    r.stato === 'in_attesa_cash' ? 'bg-yellow-100 text-yellow-700' :
                                    'bg-red-100 text-red-700'
                                  }
                                >
                                  {r.stato === 'in_attesa' ? 'In Attesa' : 
                                   r.stato === 'approvata' ? 'Approvata' : 
                                   r.stato === 'pagata' ? 'Pagata' : 
                                   r.stato === 'in_attesa_cash' ? '💵 Contanti - Da Confermare' : 'Rifiutata'}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-right">
                                {r.stato === 'in_attesa' && (
                                  <div className="flex items-center justify-end gap-1">
                                    <Button
                                      variant="ghost"
                                      size="icon"
                                      className="h-8 w-8 text-green-600 hover:text-green-700 hover:bg-green-100"
                                      data-testid={`approva-richiesta-${r.id}`}
                                      onClick={() => handleApprovaRichiesta(r.id)}
                                    >
                                      <Check className="w-4 h-4" />
                                    </Button>
                                    <Button
                                      variant="ghost"
                                      size="icon"
                                      className="h-8 w-8 text-red-600 hover:text-red-700 hover:bg-red-100"
                                      data-testid={`rifiuta-richiesta-${r.id}`}
                                      onClick={() => handleRifiutaRichiesta(r.id)}
                                    >
                                      <XCircle className="w-4 h-4" />
                                    </Button>
                                  </div>
                                )}
                                {(r.stato === 'approvata' || r.stato === 'in_attesa_cash') && (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    className="text-green-600 border-green-300 hover:bg-green-50"
                                    data-testid={`mark-paid-${r.id}`}
                                    onClick={() => handleMarkAsPaid(r.id)}
                                  >
                                    <Banknote className="w-4 h-4 mr-1" />
                                    {r.stato === 'in_attesa_cash' ? 'Conferma Pagamento' : 'Pagato'}
                                  </Button>
                                )}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                      
                      {richiesteExtra.length === 0 && (
                        <div className="text-center py-12 text-muted-foreground">
                          <CreditCard className="w-12 h-12 mx-auto mb-4 opacity-30" />
                          <p>Nessuna richiesta di lezione extra</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Lista Attesa Tab */}
              {activeTab === 'lista-attesa' && (
                <div className="space-y-6 animate-fade-in">
                  <h1 className="font-heading text-2xl lg:text-3xl">Lista d'Attesa</h1>

                  <Card className="border-0 shadow-sm overflow-hidden">
                    <CardContent className="p-0">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Cliente</TableHead>
                            <TableHead>Lezione</TableHead>
                            <TableHead>Data</TableHead>
                            <TableHead className="hidden sm:table-cell">Orario</TableHead>
                            <TableHead>Notificato</TableHead>
                            <TableHead className="text-right">Azioni</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {listaAttesa.map((entry) => (
                            <TableRow key={entry.id}>
                              <TableCell>
                                <div>
                                  <p className="font-medium">{entry.cliente_nome}</p>
                                  <p className="text-sm text-muted-foreground">{entry.cliente_email}</p>
                                </div>
                              </TableCell>
                              <TableCell>
                                <Badge className={LESSON_COLORS[entry.tipo_lezione]}>{entry.tipo_lezione_nome}</Badge>
                              </TableCell>
                              <TableCell>
                                {format(parseISO(entry.data), 'd MMM yyyy', { locale: it })}
                              </TableCell>
                              <TableCell className="hidden sm:table-cell">{entry.ora_inizio}</TableCell>
                              <TableCell>
                                <Badge variant={entry.notificato ? 'default' : 'secondary'}>
                                  {entry.notificato ? 'Sì' : 'No'}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-right">
                                <Button
                                  variant="ghost"
                                  size="icon"
                                  className="h-8 w-8 text-destructive hover:text-destructive"
                                  data-testid={`remove-waitlist-${entry.id}`}
                                  onClick={() => handleRemoveFromWaitlist(entry.id)}
                                >
                                  <Trash2 className="w-4 h-4" />
                                </Button>
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                      
                      {listaAttesa.length === 0 && (
                        <div className="text-center py-12 text-muted-foreground">
                          <ListOrdered className="w-12 h-12 mx-auto mb-4 opacity-30" />
                          <p>Nessuno in lista d'attesa</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Blocchi Calendario Tab */}
              {activeTab === 'blocchi' && (
                <div className="space-y-6 animate-fade-in">
                  <div className="flex items-center justify-between">
                    <h1 className="font-heading text-2xl lg:text-3xl">Blocchi Calendario</h1>
                    <Button onClick={() => setBloccoDialog(true)} className="gap-2">
                      <Plus className="w-4 h-4" />
                      Nuovo Blocco
                    </Button>
                  </div>

                  <Card className="border-0 shadow-sm">
                    <CardHeader>
                      <CardTitle className="font-heading text-lg flex items-center gap-2">
                        <CalendarOff className="w-5 h-5" />
                        Blocchi Attivi
                      </CardTitle>
                      <CardDescription>
                        Gestisci i giorni e le fasce orarie bloccate per le prenotazioni
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      {blocchi.length > 0 ? (
                        <Table>
                          <TableHeader>
                            <TableRow>
                              <TableHead>Data</TableHead>
                              <TableHead>Tipo</TableHead>
                              <TableHead>Orario</TableHead>
                              <TableHead>Servizi</TableHead>
                              <TableHead>Motivo</TableHead>
                              <TableHead className="text-right">Azioni</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {blocchi.sort((a, b) => a.data.localeCompare(b.data)).map((blocco) => (
                              <TableRow key={blocco.id}>
                                <TableCell className="font-medium">
                                  {format(parseISO(blocco.data), 'dd/MM/yyyy', { locale: it })}
                                </TableCell>
                                <TableCell>
                                  <Badge variant={blocco.tutto_il_giorno ? 'destructive' : 'secondary'}>
                                    {blocco.tutto_il_giorno ? 'Giorno Intero' : 'Fascia Oraria'}
                                  </Badge>
                                </TableCell>
                                <TableCell>
                                  {blocco.tutto_il_giorno ? 'Tutto il giorno' : `${blocco.ora_inizio} - ${blocco.ora_fine}`}
                                </TableCell>
                                <TableCell>
                                  {blocco.servizi.includes('all') ? 'Tutti' : blocco.servizi.join(', ')}
                                </TableCell>
                                <TableCell>{blocco.motivo || '-'}</TableCell>
                                <TableCell className="text-right">
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="h-8 w-8 text-red-600 hover:text-red-700 hover:bg-red-100"
                                    onClick={() => handleDeleteBlocco(blocco.id)}
                                  >
                                    <Trash2 className="w-4 h-4" />
                                  </Button>
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      ) : (
                        <div className="text-center py-12 text-muted-foreground">
                          <CalendarOff className="w-12 h-12 mx-auto mb-4 opacity-30" />
                          <p>Nessun blocco attivo</p>
                          <p className="text-sm mt-2">Crea un blocco per impedire prenotazioni in determinati giorni o fasce orarie</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              )}

              {/* Impostazioni Tab */}
              {activeTab === 'impostazioni' && (
                <div className="space-y-6 animate-fade-in">
                  <h1 className="font-heading text-2xl lg:text-3xl">Impostazioni Palestra</h1>

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Logo Upload */}
                    <Card className="border-0 shadow-sm">
                      <CardHeader>
                        <CardTitle className="font-heading text-lg">Logo Palestra</CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        {logoSrc ? (
                          <div className="flex items-center gap-4">
                            <img 
                              src={logoSrc} 
                              alt="Logo" 
                              className="h-20 w-auto object-contain rounded-lg border p-2"
                            />
                            <Button
                              variant="destructive"
                              size="sm"
                              onClick={handleDeleteLogo}
                            >
                              <Trash2 className="w-4 h-4 mr-2" />
                              Rimuovi
                            </Button>
                          </div>
                        ) : (
                          <div className="border-2 border-dashed border-border rounded-xl p-8 text-center">
                            <Upload className="w-8 h-8 mx-auto mb-2 text-muted-foreground" />
                            <p className="text-sm text-muted-foreground">Nessun logo caricato</p>
                          </div>
                        )}
                        
                        <div>
                          <Label htmlFor="logo-upload" className="cursor-pointer">
                            <div className="flex items-center gap-2 text-primary hover:underline">
                              <Upload className="w-4 h-4" />
                              {logoSrc ? 'Cambia logo' : 'Carica logo'}
                            </div>
                          </Label>
                          <Input
                            id="logo-upload"
                            type="file"
                            accept="image/*"
                            className="hidden"
                            onChange={handleLogoUpload}
                            disabled={uploading}
                          />
                          <p className="text-xs text-muted-foreground mt-1">
                            Formati: JPG, PNG, GIF, WEBP, SVG. Max 5MB.
                          </p>
                        </div>
                      </CardContent>
                    </Card>

                    {/* Dati Palestra */}
                    <Card className="border-0 shadow-sm">
                      <CardHeader>
                        <CardTitle className="font-heading text-lg">Dati Palestra</CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="space-y-2">
                          <Label htmlFor="gym_name">Nome Palestra</Label>
                          <Input
                            id="gym_name"
                            data-testid="settings-gym-name"
                            value={settingsForm.gym_name}
                            onChange={(e) => setSettingsForm({ ...settingsForm, gym_name: e.target.value })}
                            placeholder="PilatesFlow Studio"
                          />
                        </div>

                        <div className="space-y-2">
                          <Label htmlFor="address">Indirizzo</Label>
                          <Input
                            id="address"
                            data-testid="settings-address"
                            value={settingsForm.address}
                            onChange={(e) => setSettingsForm({ ...settingsForm, address: e.target.value })}
                            placeholder="Via Roma 123, Milano"
                          />
                        </div>

                        <div className="grid grid-cols-2 gap-4">
                          <div className="space-y-2">
                            <Label htmlFor="phone">Telefono</Label>
                            <Input
                              id="phone"
                              data-testid="settings-phone"
                              value={settingsForm.phone}
                              onChange={(e) => setSettingsForm({ ...settingsForm, phone: e.target.value })}
                              placeholder="+39 02 1234567"
                            />
                          </div>
                          <div className="space-y-2">
                            <Label htmlFor="email">Email</Label>
                            <Input
                              id="email"
                              data-testid="settings-email"
                              type="email"
                              value={settingsForm.email}
                              onChange={(e) => setSettingsForm({ ...settingsForm, email: e.target.value })}
                              placeholder="info@pilatesflow.it"
                            />
                          </div>
                        </div>
                      </CardContent>
                    </Card>

                    {/* Prezzo Lezione Extra */}
                    <Card className="border-0 shadow-sm">
                      <CardHeader>
                        <CardTitle className="font-heading text-lg flex items-center gap-2">
                          <CreditCard className="w-5 h-5" />
                          Lezione Extra a Pagamento
                        </CardTitle>
                      </CardHeader>
                      <CardContent className="space-y-4">
                        <div className="space-y-2">
                          <Label htmlFor="extra_price">Prezzo Lezione Extra (€)</Label>
                          <Input
                            id="extra_price"
                            data-testid="settings-extra-price"
                            type="number"
                            step="0.01"
                            value={settingsForm.extra_lesson_price}
                            onChange={(e) => setSettingsForm({ ...settingsForm, extra_lesson_price: e.target.value })}
                            placeholder="es. 15.00"
                          />
                          <p className="text-xs text-muted-foreground">
                            Prezzo per la 4a lezione settimanale (opzionale, da definire)
                          </p>
                        </div>
                      </CardContent>
                    </Card>

                    {/* Info Orari */}
                    <Card className="border-0 shadow-sm bg-secondary/30">
                      <CardHeader>
                        <CardTitle className="font-heading text-lg">Informazioni Orari</CardTitle>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-2 text-sm text-muted-foreground">
                          <p><strong>Giorni di apertura:</strong> Lunedì - Venerdì</p>
                          <p><strong>Orario:</strong> 8:00 - 20:00</p>
                          <p><strong>Durata slot:</strong> 60 minuti</p>
                        </div>
                      </CardContent>
                    </Card>
                  </div>

                  {/* Calendario Lezioni */}
                  <Card className="border-0 shadow-sm mt-6">
                    <CardHeader>
                      <CardTitle className="font-heading text-lg flex items-center gap-2">
                        <CalendarDays className="w-5 h-5" />
                        Calendario Disponibilità Lezioni
                      </CardTitle>
                      <p className="text-sm text-muted-foreground">
                        Configura giorni e fasce orarie per ogni tipo di lezione. Clicca su un giorno attivo per configurare gli orari.
                      </p>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-6">
                        {[
                          { id: 'pilates_macchinari', nome: 'Pilates Macchinari', color: 'bg-purple-100 text-purple-700', borderColor: 'border-purple-300' },
                          { id: 'pilates_tappetino', nome: 'Pilates Tappetino', color: 'bg-blue-100 text-blue-700', borderColor: 'border-blue-300' },
                          { id: 'fitness', nome: 'Fitness', color: 'bg-green-100 text-green-700', borderColor: 'border-green-300' },
                          { id: 'yoga', nome: 'Yoga', color: 'bg-amber-100 text-amber-700', borderColor: 'border-amber-300' }
                        ].map((lesson) => (
                          <div key={lesson.id} className={`border rounded-lg p-4 ${lesson.borderColor}`}>
                            <div className="flex items-center justify-between mb-3">
                              <Badge className={`${lesson.color} border-0 text-sm px-3 py-1`}>
                                {lesson.nome}
                              </Badge>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => setExpandedLesson(expandedLesson === lesson.id ? null : lesson.id)}
                              >
                                {expandedLesson === lesson.id ? 'Chiudi' : 'Configura Orari'}
                              </Button>
                            </div>
                            
                            {/* Days checkboxes */}
                            <div className="flex items-center gap-4 flex-wrap">
                              {['Lun', 'Mar', 'Mer', 'Gio', 'Ven'].map((dayName, day) => {
                                const isActive = (lessonSchedule[lesson.id] || []).includes(day);
                                const hasCustomTimes = lessonTimeslots[lesson.id]?.[day]?.length > 0;
                                return (
                                  <div key={day} className="flex flex-col items-center gap-1">
                                    <div className="flex items-center gap-2">
                                      <Checkbox
                                        data-testid={`schedule-${lesson.id}-${day}`}
                                        checked={isActive}
                                        onCheckedChange={(checked) => handleScheduleChange(lesson.id, day, checked)}
                                      />
                                      <span className={`text-sm ${isActive ? 'font-medium' : 'text-muted-foreground'}`}>
                                        {dayName}
                                      </span>
                                    </div>
                                    {isActive && hasCustomTimes && (
                                      <span className="text-xs text-primary">{lessonTimeslots[lesson.id][day].length} orari</span>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                            
                            {/* Expanded time slots configuration */}
                            {expandedLesson === lesson.id && (
                              <div className="mt-4 pt-4 border-t space-y-4">
                                <p className="text-sm text-muted-foreground">
                                  Configura le fasce orarie per ogni giorno. Se non specifichi orari, verranno usati gli slot predefiniti (ogni ora dalle 8 alle 20).
                                </p>
                                
                                <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
                                  {['Lunedì', 'Martedì', 'Mercoledì', 'Giovedì', 'Venerdì'].map((dayName, day) => {
                                    const isActive = (lessonSchedule[lesson.id] || []).includes(day);
                                    const dayTimes = lessonTimeslots[lesson.id]?.[day] || [];
                                    
                                    if (!isActive) return (
                                      <div key={day} className="p-3 bg-gray-50 rounded-lg opacity-50">
                                        <p className="font-medium text-sm mb-2">{dayName}</p>
                                        <p className="text-xs text-muted-foreground">Non attivo</p>
                                      </div>
                                    );
                                    
                                    return (
                                      <div key={day} className="p-3 bg-secondary/30 rounded-lg">
                                        <p className="font-medium text-sm mb-2">{dayName}</p>
                                        
                                        {/* Current time slots */}
                                        <div className="space-y-1 mb-2">
                                          {dayTimes.length > 0 ? (
                                            dayTimes.map((time) => (
                                              <div key={time} className="flex items-center justify-between bg-white rounded px-2 py-1 text-xs">
                                                <span>{time} - {calculateEndTime(time)}</span>
                                                <Button
                                                  variant="ghost"
                                                  size="sm"
                                                  className="h-5 w-5 p-0"
                                                  onClick={() => handleRemoveTimeslot(lesson.id, day, time)}
                                                >
                                                  <X className="w-3 h-3" />
                                                </Button>
                                              </div>
                                            ))
                                          ) : (
                                            <p className="text-xs text-muted-foreground italic">Orari predefiniti (8-20)</p>
                                          )}
                                        </div>
                                        
                                        {/* Add new time slot */}
                                        {editingTimeslot?.lessonType === lesson.id && editingTimeslot?.day === day ? (
                                          <div className="flex gap-1">
                                            <Input
                                              type="time"
                                              value={newTimeslot}
                                              onChange={(e) => setNewTimeslot(e.target.value)}
                                              className="h-7 text-xs"
                                              placeholder="HH:MM"
                                            />
                                            <Button
                                              size="sm"
                                              className="h-7 px-2"
                                              onClick={() => handleAddTimeslot(lesson.id, day)}
                                            >
                                              <Check className="w-3 h-3" />
                                            </Button>
                                            <Button
                                              size="sm"
                                              variant="ghost"
                                              className="h-7 px-2"
                                              onClick={() => {
                                                setEditingTimeslot(null);
                                                setNewTimeslot('');
                                              }}
                                            >
                                              <X className="w-3 h-3" />
                                            </Button>
                                          </div>
                                        ) : (
                                          <div className="flex gap-1">
                                            <Button
                                              size="sm"
                                              variant="outline"
                                              className="h-6 text-xs w-full"
                                              onClick={() => {
                                                setEditingTimeslot({ lessonType: lesson.id, day });
                                                setNewTimeslot('');
                                              }}
                                            >
                                              <Plus className="w-3 h-3 mr-1" /> Aggiungi
                                            </Button>
                                          </div>
                                        )}
                                        
                                        {/* Clear custom times */}
                                        {dayTimes.length > 0 && (
                                          <Button
                                            size="sm"
                                            variant="ghost"
                                            className="h-5 text-xs w-full mt-1 text-muted-foreground"
                                            onClick={() => handleClearDayTimeslots(lesson.id, day)}
                                          >
                                            Usa predefiniti
                                          </Button>
                                        )}
                                      </div>
                                    );
                                  })}
                                </div>
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                      
                      <div className="mt-6 flex justify-end">
                        <Button
                          data-testid="save-schedule-btn"
                          onClick={handleSaveSchedule}
                          className="rounded-full"
                        >
                          <Check className="w-4 h-4 mr-2" />
                          Salva Giorni Attivi
                        </Button>
                      </div>
                    </CardContent>
                  </Card>

                  <div className="pt-4">
                    <Button
                      data-testid="save-settings-btn"
                      onClick={handleSaveSettings}
                      className="rounded-full"
                    >
                      Salva Impostazioni
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </main>

      {/* Cliente Dialog */}
      <Dialog open={clienteDialog} onOpenChange={setClienteDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading">
              {editMode ? 'Modifica Abbonato' : 'Nuovo Abbonato'}
            </DialogTitle>
            <DialogDescription>
              {editMode ? 'Modifica i dati dell\'abbonato' : 'Inserisci i dati del nuovo abbonato'}
            </DialogDescription>
          </DialogHeader>
          
          <div className="space-y-4 py-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="nome">Nome</Label>
                <Input
                  id="nome"
                  data-testid="cliente-nome"
                  value={clienteForm.nome}
                  onChange={(e) => setClienteForm({ ...clienteForm, nome: e.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="cognome">Cognome</Label>
                <Input
                  id="cognome"
                  data-testid="cliente-cognome"
                  value={clienteForm.cognome}
                  onChange={(e) => setClienteForm({ ...clienteForm, cognome: e.target.value })}
                />
              </div>
            </div>
            
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                data-testid="cliente-email"
                type="email"
                value={clienteForm.email}
                onChange={(e) => setClienteForm({ ...clienteForm, email: e.target.value })}
              />
            </div>
            
            <div className="space-y-2">
              <Label htmlFor="telefono">Telefono</Label>
              <Input
                id="telefono"
                data-testid="cliente-telefono"
                value={clienteForm.telefono}
                onChange={(e) => setClienteForm({ ...clienteForm, telefono: e.target.value })}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="data_inizio">Data Inizio Abbonamento</Label>
              <Input
                id="data_inizio"
                data-testid="cliente-data-inizio"
                type="date"
                value={clienteForm.data_inizio_abbonamento}
                onChange={(e) => setClienteForm({ ...clienteForm, data_inizio_abbonamento: e.target.value })}
              />
              <p className="text-xs text-muted-foreground">
                La scadenza mensile sarà calcolata automaticamente
              </p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="data_certificato">Data Certificato Medico</Label>
              <Input
                id="data_certificato"
                data-testid="cliente-data-certificato"
                type="date"
                value={clienteForm.data_certificato_medico}
                onChange={(e) => setClienteForm({ ...clienteForm, data_certificato_medico: e.target.value })}
              />
              <p className="text-xs text-muted-foreground">
                Data di consegna del certificato. Scade dopo 12 mesi. Verrà inviato promemoria 7 giorni prima.
              </p>
            </div>
          </div>
          
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setClienteDialog(false)}
              className="rounded-full"
            >
              Annulla
            </Button>
            <Button
              onClick={handleSaveCliente}
              className="rounded-full"
              data-testid="save-cliente-btn"
            >
              {editMode ? 'Salva Modifiche' : 'Crea Abbonato'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Dialog */}
      <Dialog open={deleteDialog} onOpenChange={setDeleteDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading">Elimina Abbonato</DialogTitle>
            <DialogDescription>
              Sei sicuro di voler eliminare {selectedCliente?.nome} {selectedCliente?.cognome}?
              Questa azione non può essere annullata.
            </DialogDescription>
          </DialogHeader>
          
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setDeleteDialog(false)}
              className="rounded-full"
            >
              Annulla
            </Button>
            <Button
              variant="destructive"
              onClick={handleDeleteCliente}
              className="rounded-full"
              data-testid="confirm-delete-btn"
            >
              Elimina
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Blocco Dialog */}
      <Dialog open={bloccoDialog} onOpenChange={setBloccoDialog}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading">Nuovo Blocco Calendario</DialogTitle>
            <DialogDescription>
              Crea un blocco per impedire prenotazioni in una data o fascia oraria specifica
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label>Data</Label>
              <Input
                type="date"
                value={bloccoForm.data}
                onChange={(e) => setBloccoForm({...bloccoForm, data: e.target.value})}
              />
            </div>
            
            <div className="flex items-center space-x-2">
              <Switch
                id="tutto-giorno"
                checked={bloccoForm.tutto_il_giorno}
                onCheckedChange={(checked) => setBloccoForm({...bloccoForm, tutto_il_giorno: checked})}
              />
              <Label htmlFor="tutto-giorno">Blocca tutto il giorno</Label>
            </div>
            
            {!bloccoForm.tutto_il_giorno && (
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Ora Inizio</Label>
                  <Input
                    type="time"
                    value={bloccoForm.ora_inizio}
                    onChange={(e) => setBloccoForm({...bloccoForm, ora_inizio: e.target.value})}
                  />
                </div>
                <div className="space-y-2">
                  <Label>Ora Fine</Label>
                  <Input
                    type="time"
                    value={bloccoForm.ora_fine}
                    onChange={(e) => setBloccoForm({...bloccoForm, ora_fine: e.target.value})}
                  />
                </div>
              </div>
            )}
            
            <div className="space-y-2">
              <Label>Servizi da bloccare</Label>
              <select
                className="w-full p-2 border rounded-md"
                value={bloccoForm.servizi[0]}
                onChange={(e) => setBloccoForm({...bloccoForm, servizi: [e.target.value]})}
              >
                <option value="all">Tutti i servizi</option>
                <option value="pilates_macchinari">Pilates Macchinari</option>
                <option value="pilates_tappetino">Pilates Tappetino</option>
                <option value="fitness">Fitness</option>
                <option value="yoga">Yoga</option>
              </select>
            </div>
            
            <div className="space-y-2">
              <Label>Motivo (opzionale)</Label>
              <Input
                placeholder="Es: Ferie, Manutenzione, ecc."
                value={bloccoForm.motivo}
                onChange={(e) => setBloccoForm({...bloccoForm, motivo: e.target.value})}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setBloccoDialog(false)}>
              Annulla
            </Button>
            <Button onClick={handleCreateBlocco}>
              <Plus className="w-4 h-4 mr-2" />
              Crea Blocco
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
