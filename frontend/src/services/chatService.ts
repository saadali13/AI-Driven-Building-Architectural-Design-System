import {
  ChatMessage,
  ConversationThread,
  UserRole,
  MessageAttachment,
} from '../types';

const STORAGE_KEY_CONVERSATIONS = 'archicraft_chat_conversations';
const STORAGE_KEY_MESSAGES = 'archicraft_chat_messages';

export const INITIAL_CONVERSATIONS: ConversationThread[] = [
  {
    id: 'conv_01',
    type: 'project_discussion',
    title: '10 Marla Cantilever Villa - Architecture Review',
    projectId: 'proj_demo_10m',
    projectTitle: '10 Marla Cantilever Villa',
    participantIds: ['usr_customer_demo', 'prof_arch_01'],
    participants: [
      {
        id: 'usr_customer_demo',
        name: 'Malik Zeeshan',
        role: 'customer',
        avatar: 'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?auto=format&fit=crop&w=400&q=80',
        isOnline: true,
      },
      {
        id: 'prof_arch_01',
        name: 'Ar. Tariq Mansoor, PCATP',
        role: 'architect',
        firmName: 'Studio Mansoor & Associates',
        avatar: 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80',
        isOnline: true,
      },
    ],
    lastMessage: {
      content: 'I have checked your 2D CAD floor plan. The central OTS shaft ensures ample daylight for both ground floor bedrooms.',
      timestamp: new Date(Date.now() - 1000 * 60 * 35).toISOString(),
      senderId: 'prof_arch_01',
      isRead: false,
    },
    unreadCount: 1,
    createdAt: new Date(Date.now() - 1000 * 60 * 60 * 24 * 3).toISOString(),
    updatedAt: new Date(Date.now() - 1000 * 60 * 35).toISOString(),
  },
  {
    id: 'conv_02',
    type: 'marketplace_inquiry',
    title: 'Turnkey Construction Quotation - Al-Madina Builders',
    participantIds: ['usr_customer_demo', 'prof_cont_01'],
    participants: [
      {
        id: 'usr_customer_demo',
        name: 'Malik Zeeshan',
        role: 'customer',
        avatar: 'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?auto=format&fit=crop&w=400&q=80',
        isOnline: true,
      },
      {
        id: 'prof_cont_01',
        name: 'Haji Aslam Chaudhry (C&B)',
        role: 'contractor',
        firmName: 'Al-Madina Construction',
        avatar: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=400&q=80',
        isOnline: false,
      },
    ],
    lastMessage: {
      content: 'Salam Malik Sahab, I reviewed the preliminary BOQ estimate. We can execute the grey structure within PKR 4,800,000 using Mughal Grade-60 steel.',
      timestamp: new Date(Date.now() - 1000 * 60 * 60 * 4).toISOString(),
      senderId: 'prof_cont_01',
      isRead: true,
    },
    unreadCount: 0,
    createdAt: new Date(Date.now() - 1000 * 60 * 60 * 24 * 5).toISOString(),
    updatedAt: new Date(Date.now() - 1000 * 60 * 60 * 4).toISOString(),
  },
];

export const INITIAL_MESSAGES: Record<string, ChatMessage[]> = {
  conv_01: [
    {
      id: 'msg_01',
      conversationId: 'conv_01',
      senderId: 'usr_customer_demo',
      senderName: 'Malik Zeeshan',
      senderRole: 'customer',
      content: 'Salam Ar. Tariq! I generated this preliminary 10 Marla double-storey house plan via ArchiCraft AI. Could you review the circulation between the dirty kitchen and dining room?',
      timestamp: new Date(Date.now() - 1000 * 60 * 60 * 2).toISOString(),
      isRead: true,
      attachment: {
        type: 'floor_plan_preview',
        fileName: '10_Marla_Ground_Floor_Plan_v1.dxf',
        fileUrl: '#',
        projectId: 'proj_demo_10m',
      },
    },
    {
      id: 'msg_02',
      conversationId: 'conv_01',
      senderId: 'prof_arch_01',
      senderName: 'Ar. Tariq Mansoor, PCATP',
      senderRole: 'architect',
      content: 'Walaikum Assalam! The layout geometry is well-proportioned. The drawing room has a clean independent powder room access directly from the front porch corridor.',
      timestamp: new Date(Date.now() - 1000 * 60 * 50).toISOString(),
      isRead: true,
    },
    {
      id: 'msg_03',
      conversationId: 'conv_01',
      senderId: 'prof_arch_01',
      senderName: 'Ar. Tariq Mansoor, PCATP',
      senderRole: 'architect',
      content: 'I have checked your 2D CAD floor plan. The central OTS shaft ensures ample daylight for both ground floor bedrooms.',
      timestamp: new Date(Date.now() - 1000 * 60 * 35).toISOString(),
      isRead: false,
    },
  ],
  conv_02: [
    {
      id: 'msg_10',
      conversationId: 'conv_02',
      senderId: 'usr_customer_demo',
      senderName: 'Malik Zeeshan',
      senderRole: 'customer',
      content: 'Salam Haji Sahab, we are planning to start foundation excavation next month in DHA Phase 2. Can you provide a rate breakdown for the grey structure?',
      timestamp: new Date(Date.now() - 1000 * 60 * 60 * 6).toISOString(),
      isRead: true,
    },
    {
      id: 'msg_11',
      conversationId: 'conv_02',
      senderId: 'prof_cont_01',
      senderName: 'Haji Aslam Chaudhry (C&B)',
      senderRole: 'contractor',
      content: 'Salam Malik Sahab, I reviewed the preliminary BOQ estimate. We can execute the grey structure within PKR 4,800,000 using Mughal Grade-60 steel.',
      timestamp: new Date(Date.now() - 1000 * 60 * 60 * 4).toISOString(),
      isRead: true,
      attachment: {
        type: 'boq_spreadsheet',
        fileName: 'AlMadina_10Marla_BOQ_Estimate_2026.pdf',
        fileUrl: '#',
      },
    },
  ],
};

class ChatService {
  private getStorage<T>(key: string, fallback: T): T {
    try {
      const data = localStorage.getItem(key);
      if (data) return JSON.parse(data);
    } catch (e) {
      console.warn(`Failed reading chat storage ${key}:`, e);
    }
    return fallback;
  }

  private setStorage<T>(key: string, data: T): void {
    try {
      localStorage.setItem(key, JSON.stringify(data));
    } catch (e) {
      console.warn(`Failed writing chat storage ${key}:`, e);
    }
  }

  getConversations(userId?: string): ConversationThread[] {
    let threads = this.getStorage<ConversationThread[]>(STORAGE_KEY_CONVERSATIONS, INITIAL_CONVERSATIONS);
    if (userId) {
      threads = threads.filter((t) => t.participantIds.includes(userId));
    }
    // Sort by latest message descending
    return threads.sort((a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime());
  }

  getConversationById(conversationId: string): ConversationThread | undefined {
    const list = this.getConversations();
    return list.find((c) => c.id === conversationId);
  }

  getMessages(conversationId: string): ChatMessage[] {
    const all = this.getStorage<Record<string, ChatMessage[]>>(STORAGE_KEY_MESSAGES, INITIAL_MESSAGES);
    return all[conversationId] || [];
  }

  sendMessage(params: {
    conversationId: string;
    senderId: string;
    senderName: string;
    senderRole: UserRole;
    content: string;
    attachment?: MessageAttachment;
  }): ChatMessage {
    const allMessages = this.getStorage<Record<string, ChatMessage[]>>(STORAGE_KEY_MESSAGES, INITIAL_MESSAGES);
    const conversations = this.getConversations();

    const newMsg: ChatMessage = {
      id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 5)}`,
      conversationId: params.conversationId,
      senderId: params.senderId,
      senderName: params.senderName,
      senderRole: params.senderRole,
      content: params.content,
      timestamp: new Date().toISOString(),
      isRead: false,
      attachment: params.attachment,
    };

    if (!allMessages[params.conversationId]) {
      allMessages[params.conversationId] = [];
    }
    allMessages[params.conversationId].push(newMsg);
    this.setStorage(STORAGE_KEY_MESSAGES, allMessages);

    // Update conversation metadata
    const targetConv = conversations.find((c) => c.id === params.conversationId);
    if (targetConv) {
      targetConv.lastMessage = {
        content: params.content || (params.attachment ? `[Attachment: ${params.attachment.fileName}]` : ''),
        timestamp: newMsg.timestamp,
        senderId: params.senderId,
        isRead: false,
      };
      targetConv.updatedAt = newMsg.timestamp;
      this.setStorage(STORAGE_KEY_CONVERSATIONS, conversations);
    }

    return newMsg;
  }

  startOrGetConversation(params: {
    type: ConversationThread['type'];
    title: string;
    initiatorUser: { id: string; name: string; role: UserRole; avatar?: string };
    targetUser: { id: string; name: string; role: UserRole; avatar?: string; firmName?: string };
    projectId?: string;
    projectTitle?: string;
    initialMessageText?: string;
  }): ConversationThread {
    const conversations = this.getConversations();
    const existing = conversations.find(
      (c) =>
        c.participantIds.includes(params.initiatorUser.id) &&
        c.participantIds.includes(params.targetUser.id) &&
        (!params.projectId || c.projectId === params.projectId)
    );

    if (existing) {
      if (params.initialMessageText) {
        this.sendMessage({
          conversationId: existing.id,
          senderId: params.initiatorUser.id,
          senderName: params.initiatorUser.name,
          senderRole: params.initiatorUser.role,
          content: params.initialMessageText,
        });
      }
      return existing;
    }

    const newConv: ConversationThread = {
      id: `conv_${Date.now()}`,
      type: params.type,
      title: params.title,
      projectId: params.projectId,
      projectTitle: params.projectTitle,
      participantIds: [params.initiatorUser.id, params.targetUser.id],
      participants: [
        {
          id: params.initiatorUser.id,
          name: params.initiatorUser.name,
          role: params.initiatorUser.role,
          avatar: params.initiatorUser.avatar,
          isOnline: true,
        },
        {
          id: params.targetUser.id,
          name: params.targetUser.name,
          role: params.targetUser.role,
          avatar: params.targetUser.avatar,
          firmName: params.targetUser.firmName,
          isOnline: true,
        },
      ],
      unreadCount: 0,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };

    conversations.unshift(newConv);
    this.setStorage(STORAGE_KEY_CONVERSATIONS, conversations);

    if (params.initialMessageText) {
      this.sendMessage({
        conversationId: newConv.id,
        senderId: params.initiatorUser.id,
        senderName: params.initiatorUser.name,
        senderRole: params.initiatorUser.role,
        content: params.initialMessageText,
      });
    }

    return newConv;
  }

  markAsRead(conversationId: string, currentUserId: string): void {
    const allMessages = this.getStorage<Record<string, ChatMessage[]>>(STORAGE_KEY_MESSAGES, INITIAL_MESSAGES);
    const conversations = this.getConversations();

    if (allMessages[conversationId]) {
      allMessages[conversationId].forEach((m) => {
        if (m.senderId !== currentUserId) {
          m.isRead = true;
        }
      });
      this.setStorage(STORAGE_KEY_MESSAGES, allMessages);
    }

    const targetConv = conversations.find((c) => c.id === conversationId);
    if (targetConv) {
      if (targetConv.lastMessage && targetConv.lastMessage.senderId !== currentUserId) {
        targetConv.lastMessage.isRead = true;
      }
      targetConv.unreadCount = 0;
      this.setStorage(STORAGE_KEY_CONVERSATIONS, conversations);
    }
  }

  getTotalUnreadCount(userId: string): number {
    const list = this.getConversations(userId);
    return list.reduce((acc, conv) => {
      const messages = this.getMessages(conv.id);
      const unreadForUser = messages.filter((m) => m.senderId !== userId && !m.isRead).length;
      return acc + unreadForUser;
    }, 0);
  }
}

export const chatService = new ChatService();
