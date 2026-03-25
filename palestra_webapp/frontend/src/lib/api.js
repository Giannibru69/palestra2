import axios from 'axios';

const API_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${API_URL}/api`;

// Create axios instance
const api = axios.create({
  baseURL: API,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Auth APIs
export const loginCliente = async (pin) => {
  const response = await api.post(`/cliente/login?pin=${pin}`);
  return response.data;
};

export const loginAdmin = async (username, password) => {
  const response = await api.post('/admin/login', { username, password });
  return response.data;
};

export const verifyAdminToken = async (token) => {
  const response = await api.post(`/admin/verify?token=${token}`);
  return response.data;
};

export const setupAdmin = async () => {
  const response = await api.post('/admin/setup');
  return response.data;
};

// Settings APIs
export const getSettings = async () => {
  const response = await api.get('/settings');
  return response.data;
};

export const updateSettings = async (settings) => {
  const response = await api.put('/settings', settings);
  return response.data;
};

export const uploadLogo = async (file) => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post('/settings/upload-logo', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  });
  return response.data;
};

export const deleteLogo = async () => {
  const response = await api.delete('/settings/logo');
  return response.data;
};

// Lesson Schedule APIs
export const getLessonSchedule = async () => {
  const response = await api.get('/lesson-schedule');
  return response.data;
};

export const updateLessonSchedule = async (schedule) => {
  const response = await api.put('/lesson-schedule', schedule);
  return response.data;
};

export const getLessonTypes = async () => {
  const response = await api.get('/lesson-types');
  return response.data;
};

export const getLessonTimeslots = async () => {
  const response = await api.get('/lesson-timeslots');
  return response.data;
};

export const updateLessonTimeslots = async (timeslots) => {
  const response = await api.put('/lesson-timeslots', timeslots);
  return response.data;
};

export const updateLessonDayTimeslots = async (lessonType, day, times) => {
  const response = await api.put(`/lesson-timeslots/${lessonType}/${day}`, times);
  return response.data;
};

export const deleteLessonDayTimeslots = async (lessonType, day) => {
  const response = await api.delete(`/lesson-timeslots/${lessonType}/${day}`);
  return response.data;
};

// Clienti APIs
export const getClienti = async () => {
  const response = await api.get('/clienti');
  return response.data;
};

export const getCliente = async (clienteId) => {
  const response = await api.get(`/clienti/${clienteId}`);
  return response.data;
};

export const createCliente = async (clienteData) => {
  const response = await api.post('/clienti', clienteData);
  return response.data;
};

export const updateCliente = async (clienteId, updateData) => {
  const response = await api.put(`/clienti/${clienteId}`, updateData);
  return response.data;
};

export const deleteCliente = async (clienteId) => {
  const response = await api.delete(`/clienti/${clienteId}`);
  return response.data;
};

export const regeneratePin = async (clienteId) => {
  const response = await api.post(`/clienti/${clienteId}/regenerate-pin`);
  return response.data;
};

// Prenotazioni APIs
export const getPrenotazioni = async (data = null, clienteId = null) => {
  const params = new URLSearchParams();
  if (data) params.append('data', data);
  if (clienteId) params.append('cliente_id', clienteId);
  const response = await api.get(`/prenotazioni?${params.toString()}`);
  return response.data;
};

export const getPrenotazioniCliente = async (clienteId) => {
  const response = await api.get(`/prenotazioni/cliente/${clienteId}`);
  return response.data;
};

export const createPrenotazione = async (prenotazioneData) => {
  const response = await api.post('/prenotazioni', prenotazioneData);
  return response.data;
};

export const cancelPrenotazione = async (prenotazioneId, clienteId) => {
  const response = await api.delete(`/prenotazioni/${prenotazioneId}?cliente_id=${clienteId}`);
  return response.data;
};

export const adminCancelPrenotazione = async (prenotazioneId) => {
  const response = await api.delete(`/prenotazioni/${prenotazioneId}/admin`);
  return response.data;
};

// Slots APIs
export const getSlots = async (data) => {
  const response = await api.get(`/slots/${data}`);
  return response.data;
};

export const getSlotsForCliente = async (data, clienteId) => {
  const response = await api.get(`/slots/${data}/cliente/${clienteId}`);
  return response.data;
};

// Lista Attesa APIs
export const getListaAttesa = async () => {
  const response = await api.get('/lista-attesa');
  return response.data;
};

export const addToListaAttesa = async (entryData) => {
  const response = await api.post('/lista-attesa', entryData);
  return response.data;
};

export const removeFromListaAttesa = async (entryId) => {
  const response = await api.delete(`/lista-attesa/${entryId}`);
  return response.data;
};

// Tipi Lezione APIs
export const getTipiLezione = async () => {
  const response = await api.get('/tipi-lezione');
  return response.data;
};

// Stats APIs
export const getStats = async () => {
  const response = await api.get('/stats');
  return response.data;
};

// Agenda APIs
export const getAgenda = async (data) => {
  const response = await api.get(`/agenda/${data}`);
  return response.data;
};

// Richieste Extra APIs
export const getRichiesteExtra = async (stato = null) => {
  const params = stato ? `?stato=${stato}` : '';
  const response = await api.get(`/richieste-extra${params}`);
  return response.data;
};

export const createRichiestaExtra = async (richiestaData) => {
  const response = await api.post('/richieste-extra', richiestaData);
  return response.data;
};

export const approvaRichiestaExtra = async (richiestaId) => {
  const response = await api.put(`/richieste-extra/${richiestaId}/approva`);
  return response.data;
};

export const rifiutaRichiestaExtra = async (richiestaId, note = null) => {
  const params = note ? `?note=${encodeURIComponent(note)}` : '';
  const response = await api.put(`/richieste-extra/${richiestaId}/rifiuta${params}`);
  return response.data;
};

export const markRichiestaAsPaid = async (richiestaId) => {
  const response = await api.post(`/richieste-extra/${richiestaId}/mark-paid`);
  return response.data;
};

export const getRichiesteCliente = async (clienteId) => {
  const response = await api.get(`/richieste-extra/cliente/${clienteId}`);
  return response.data;
};

// Abbonamento APIs
export const getClientiInScadenza = async (giorni = 3) => {
  const response = await api.get(`/clienti-in-scadenza?giorni=${giorni}`);
  return response.data;
};

export const rinnovaAbbonamento = async (clienteId) => {
  const response = await api.post(`/clienti/${clienteId}/rinnova-abbonamento`);
  return response.data;
};

// Certificati Medici APIs
export const getClientiCertificatiInScadenza = async (giorni = 7) => {
  const response = await api.get(`/clienti/certificati-in-scadenza?giorni=${giorni}`);
  return response.data;
};

export const sendCertificatiReminders = async () => {
  const response = await api.post('/certificati/send-reminders');
  return response.data;
};

// Backup APIs
export const sendBackupNow = async () => {
  const response = await api.post('/backup/send-now');
  return response.data;
};

export const downloadBackup = () => {
  // Return URL for direct download
  return `${API}/backup/download`;
};

// Ticket Recupero APIs
export const getTicketRecuperoCliente = async (clienteId) => {
  const response = await api.get(`/ticket-recupero/cliente/${clienteId}`);
  return response.data;
};

export const getAllTicketRecupero = async () => {
  const response = await api.get('/ticket-recupero/all');
  return response.data;
};

export const createPrenotazioneRecupero = async (data) => {
  const response = await api.post('/prenotazioni/recupero', data);
  return response.data;
};

// Payment APIs
export const createPayment = async (richiestaExtraId, paymentMethod) => {
  const response = await api.post('/payments/create', {
    richiesta_extra_id: richiestaExtraId,
    payment_method: paymentMethod,
    origin_url: window.location.origin
  });
  return response.data;
};

export const getPaymentStatus = async (sessionOrOrderId) => {
  const response = await api.get(`/payments/status/${sessionOrOrderId}`);
  return response.data;
};

export const capturePayPalPayment = async (orderId) => {
  const response = await api.post(`/payments/paypal/capture/${orderId}`);
  return response.data;
};

export const getClientPayments = async (clienteId) => {
  const response = await api.get(`/payments/cliente/${clienteId}`);
  return response.data;
};

// ==================== BLOCCHI API ====================

export const getBlocchi = async () => {
  const response = await api.get('/blocchi');
  return response.data;
};

export const getBlocchiRange = async (startDate, endDate) => {
  const response = await api.get(`/blocchi/range?start_date=${startDate}&end_date=${endDate}`);
  return response.data;
};

export const createBlocco = async (bloccoData) => {
  const response = await api.post('/blocchi', bloccoData);
  return response.data;
};

export const deleteBlocco = async (bloccoId) => {
  const response = await api.delete(`/blocchi/${bloccoId}`);
  return response.data;
};

// ==================== PAGA CASH API ====================

export const richiediPagamentoCash = async (richiestaId) => {
  const response = await api.post(`/richieste-extra/${richiestaId}/richiedi-cash`);
  return response.data;
};

// ==================== CALENDARIO CLIENTE API ====================

export const getClienteCalendario = async (clienteId) => {
  const response = await api.get(`/cliente/${clienteId}/calendario`);
  return response.data;
};

export default api;
