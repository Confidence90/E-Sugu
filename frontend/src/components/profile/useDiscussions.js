import { useEffect, useRef, useState } from 'react';
import axios from 'axios';
import { toast } from 'react-toastify';
import { API, authHeaders } from './api';

const POLL_INTERVAL_MS = 5000;

/** Discussions de l'utilisateur et messagerie (onglet "messages"). */
export default function useDiscussions(activeTab) {
  const [discussions, setDiscussions] = useState([]);
  const [selectedDiscussion, setSelectedDiscussion] = useState(null);
  const [messages, setMessages] = useState([]);
  const [newMessage, setNewMessage] = useState('');
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [isLoadingDiscussions, setIsLoadingDiscussions] = useState(false);
  const messagesEndRef = useRef(null);

  const fetchDiscussions = async () => {
    setIsLoadingDiscussions(true);
    try {
      const response = await axios.get(`${API}/discussion/discussions/`, { headers: authHeaders() });
      setDiscussions(response.data.results || []);
    } catch (error) {
      console.error('Erreur lors du chargement des discussions:', error);
      if (error.response?.status !== 401) {
        toast.error('Erreur lors du chargement des discussions');
      }
    } finally {
      setIsLoadingDiscussions(false);
    }
  };

  const fetchMessages = async (discussionId) => {
    setIsLoadingMessages(true);
    try {
      if (!localStorage.getItem('access_token')) {
        toast.error("Token d'authentification manquant");
        return;
      }
      const response = await axios.get(`${API}/discussion/discussions/${discussionId}/`, {
        headers: authHeaders({ 'Content-Type': 'application/json' }),
      });
      if (response.data && response.data.messages) {
        setMessages(response.data.messages);
        setSelectedDiscussion(response.data);
      }
    } catch (error) {
      console.error('Erreur détaillée:', error.response?.data);
      if (error.response?.status !== 401) {
        toast.error('Erreur lors du chargement des messages');
      }
    } finally {
      setIsLoadingMessages(false);
    }
  };

  const sendMessage = async () => {
    if (!newMessage.trim() || !selectedDiscussion) return;
    try {
      const response = await axios.post(
        `${API}/discussion/messages/`,
        { listing_id: selectedDiscussion.listing_id, content: newMessage },
        { headers: authHeaders({ 'Content-Type': 'application/json' }) },
      );
      setMessages([...messages, response.data]);
      setNewMessage('');
      toast.success('Message envoyé');
    } catch (error) {
      console.error('Erreur détaillée:', error.response?.data);
      if (error.response?.status === 404) {
        toast.error('Annonce non trouvée');
      } else if (error.response?.status === 400) {
        toast.error('Données invalides');
      } else {
        toast.error("Erreur lors de l'envoi du message");
      }
    }
  };

  // Rafraîchit la conversation ouverte toutes les 5 secondes
  useEffect(() => {
    if (activeTab !== 'messages' || !selectedDiscussion) return undefined;
    const intervalId = setInterval(() => fetchMessages(selectedDiscussion.id), POLL_INTERVAL_MS);
    return () => clearInterval(intervalId);
     
  }, [activeTab, selectedDiscussion]);

  useEffect(() => {
    if (activeTab === 'messages') fetchDiscussions();
     
  }, [activeTab]);

  // Défile jusqu'au dernier message
  useEffect(() => {
    if (messagesEndRef.current && activeTab === 'messages') {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, activeTab]);

  return {
    discussions,
    selectedDiscussion,
    setSelectedDiscussion,
    messages,
    newMessage,
    setNewMessage,
    isLoadingMessages,
    isLoadingDiscussions,
    messagesEndRef,
    fetchMessages,
    sendMessage,
  };
}

/** Nombre de messages non lus reçus par l'utilisateur dans une discussion. */
export const unreadCount = (discussion, userId) =>
  (discussion.messages || []).filter((m) => !m.is_read && m.sender.id !== userId).length;
