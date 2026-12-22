import React, { createContext, useContext, useState, useEffect } from 'react';
import { ChatMessage, ConversationThread, MessageAttachment } from '../types';
import { chatService } from '../services/chatService';
import { useAuth } from './AuthContext';

interface ChatContextType {
  conversations: ConversationThread[];
  activeConversation: ConversationThread | null;
  activeMessages: ChatMessage[];
  unreadCount: number;
  setActiveConversationId: (id: string | null) => void;
  sendMessage: (content: string, attachment?: MessageAttachment) => ChatMessage | null;
  startOrGetConversationWithUser: (params: {
    targetUser: { id: string; name: string; role: any; avatar?: string; firmName?: string };
    type?: ConversationThread['type'];
    title?: string;
    projectId?: string;
    projectTitle?: string;
    initialMessage?: string;
  }) => ConversationThread;
  markActiveAsRead: () => void;
  refreshChat: () => void;
}

const ChatContext = createContext<ChatContextType | undefined>(undefined);

export const ChatProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { currentUser } = useAuth();
  const [conversations, setConversations] = useState<ConversationThread[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [activeMessages, setActiveMessages] = useState<ChatMessage[]>([]);
  const [unreadCount, setUnreadCount] = useState<number>(0);

  const refreshChat = () => {
    if (!currentUser) {
      setConversations([]);
      setActiveMessages([]);
      setUnreadCount(0);
      return;
    }
    const convs = chatService.getConversations(currentUser.id);
    setConversations(convs);
    setUnreadCount(chatService.getTotalUnreadCount(currentUser.id));

    if (activeConversationId) {
      const msgs = chatService.getMessages(activeConversationId);
      setActiveMessages(msgs);
    }
  };

  useEffect(() => {
    refreshChat();
  }, [currentUser, activeConversationId]);

  const activeConversation = conversations.find((c) => c.id === activeConversationId) || null;

  const handleSetActiveConversationId = (id: string | null) => {
    setActiveConversationId(id);
    if (id && currentUser) {
      chatService.markAsRead(id, currentUser.id);
      refreshChat();
    }
  };

  const sendMessage = (content: string, attachment?: MessageAttachment): ChatMessage | null => {
    if (!activeConversationId || !currentUser) return null;
    const msg = chatService.sendMessage({
      conversationId: activeConversationId,
      senderId: currentUser.id,
      senderName: currentUser.name,
      senderRole: currentUser.role,
      content,
      attachment,
    });
    refreshChat();
    return msg;
  };

  const startOrGetConversationWithUser = (params: {
    targetUser: { id: string; name: string; role: any; avatar?: string; firmName?: string };
    type?: ConversationThread['type'];
    title?: string;
    projectId?: string;
    projectTitle?: string;
    initialMessage?: string;
  }): ConversationThread => {
    if (!currentUser) throw new Error('Must be logged in to chat');
    const conv = chatService.startOrGetConversation({
      type: params.type || 'direct',
      title: params.title || `Chat with ${params.targetUser.name}`,
      initiatorUser: {
        id: currentUser.id,
        name: currentUser.name,
        role: currentUser.role,
        avatar: currentUser.avatar,
      },
      targetUser: params.targetUser,
      projectId: params.projectId,
      projectTitle: params.projectTitle,
      initialMessageText: params.initialMessage,
    });
    refreshChat();
    setActiveConversationId(conv.id);
    return conv;
  };

  const markActiveAsRead = () => {
    if (activeConversationId && currentUser) {
      chatService.markAsRead(activeConversationId, currentUser.id);
      refreshChat();
    }
  };

  return (
    <ChatContext.Provider
      value={{
        conversations,
        activeConversation,
        activeMessages,
        unreadCount,
        setActiveConversationId: handleSetActiveConversationId,
        sendMessage,
        startOrGetConversationWithUser,
        markActiveAsRead,
        refreshChat,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
};

export const useChat = () => {
  const context = useContext(ChatContext);
  if (!context) {
    throw new Error('useChat must be used within a ChatProvider');
  }
  return context;
};
