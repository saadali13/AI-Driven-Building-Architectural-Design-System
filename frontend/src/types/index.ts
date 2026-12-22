export type UserRole = 'customer' | 'architect' | 'admin' | 'contractor';

export interface User {
  id: string;
  name: string;
  email: string;
  phone: string;
  role: UserRole;
  avatar?: string;
  firmName?: string;
  createdAt: string;
  status: 'active' | 'suspended' | 'pending';
}

export type PlotUnit = 'feet' | 'meters' | 'yards';
export type PlotPreset = '5_marla' | '7_marla' | '10_marla' | '1_kanal' | 'custom';

export type BuildingType = 'House' | 'Villa' | 'Apartment' | 'Commercial Building' | 'Other';
export type ArchitecturalStyle = 'Modern Contemporary' | 'Minimalist' | 'Traditional Pakistani' | 'Classical Neo-Colonial' | 'Brutalist' | 'Eco-Sustainable' | 'Spanish Villa' | 'Classical Estate' | 'Traditional Haveli';

export interface CustomRoomSpec {
  id: string;
  name: string;
  size: string; // e.g. '12x14 ft'
  floor?: 'Ground' | 'First';
}

export interface PakistaniSpecs {
  groundFloorBedrooms: number;
  firstFloorBedrooms: number;
  drawingRoomSeparate: boolean;
  powderRoomNearEntrance: boolean;
  carPorchCapacity: number; // 1, 2, 3, or 4 cars
  kitchenDirtyKitchenCombo: boolean; // Main show kitchen + dirty/mess kitchen
  prayerArea: boolean;
  servantQuarter: boolean;
  laundryRoom: boolean;
  mumtyRooftopAccess: boolean;
  courtyardVentilation: boolean;
  setbackFrontFt: number;
  setbackRearFt: number;
  setbackSidesFt: number;

  // Extended Pakistani Residential Features
  guardRoom?: boolean;

  // Formal Features
  formalDining?: boolean;
  doubleHeightFoyer?: boolean;

  // Foreign / Modern Features
  openKitchenIsland?: boolean;
  homeOffice?: boolean;
  walkInClosets?: boolean;
  pantryStore?: boolean;
  solarUtilityShaft?: boolean;

  // Custom Bedroom Sizing Preferences
  masterBedSize?: string;
  guestBedSize?: string;

  // Custom Rooms list
  customRooms?: CustomRoomSpec[];
}

export interface RoomSpec {
  id: string;
  name: string;
  floor: 'Ground' | 'First' | 'Second' | 'Rooftop';
  widthFt: number;
  lengthFt: number;
  areaSqFt: number;
  attachedBath: boolean;
  hasBalcony?: boolean;
  notes?: string;
}

export interface DesignAlternative {
  id: string;
  projectId: string;
  name: string;
  version: string;
  summary: string;
  floors: number;
  coveredAreaSqFt: number;
  bedrooms: number;
  bathrooms: number;
  carParks: number;
  style: ArchitecturalStyle;
  estimatedCostPKR: number;
  floorPlanSvgType: '5_marla_modern' | '10_marla_luxury' | '1_kanal_estate' | '7_marla_compact';
  rooms: RoomSpec[];
  naturalLightRating: number; // 1-100
  privacyRating: number;      // 1-100
  spaceEfficiencyRating: number; // 1-100
  warnings: string[];
  assumptions: string[];
  createdAt: string;
}

export interface Project {
  id: string;
  title: string;
  type: BuildingType;
  ownerId: string;
  ownerName: string;
  plotPreset: PlotPreset;
  plotWidthFt: number;
  plotLengthFt: number;
  unit: PlotUnit;
  plotAreaSqFt: number;
  assumptions?: string[];
  plotAreaMarla: number;
  floors: number;
  bedrooms: number;
  bathrooms: number;
  style: ArchitecturalStyle;
  budgetMinPKR: number;
  budgetMaxPKR: number;
  status: 'draft' | 'generating' | 'ready_for_review' | 'completed' | 'archived' | 'failed';
  creationMethod: 'prompt' | 'form';
  promptText?: string;
  pakistaniSpecs: PakistaniSpecs;
  designAlternatives: DesignAlternative[];
  selectedAlternativeId?: string;
  assignedArchitectId?: string;
  assignedArchitectName?: string;
  createdAt: string;
  updatedAt: string;
  isFavorite?: boolean;
}

export interface MaterialRateItem {
  id: string;
  material: string;
  category: 'structural' | 'finishing' | 'services' | 'labour';
  unit: string;
  currentRatePKR: number;
  lastUpdated: string;
  benchmarkSource: string;
}

export interface CostBreakdown {
  greyStructure: number;
  foundationAndEarthwork: number;
  brickworkMasonry: number;
  cementSandCrush: number;
  steelRebar: number;
  plumbingSanitary: number;
  electricalWiringConduits: number;
  flooringTilesMarbles: number;
  doorsWindowsWoodMetal: number;
  paintFinishingFalseCeiling: number;
  kitchenBathFixtures: number;
  labourCost: number;
  contingencyAllowance: number;
}

export interface CostEstimate {
  id: string;
  projectId: string;
  projectTitle: string;
  designId?: string;
  coveredAreaSqFt: number;
  floors: number;
  category: 'economy' | 'standard' | 'premium' | 'luxury';
  regionalCity: 'Islamabad/Rawalpindi' | 'Lahore' | 'Karachi' | 'Peshawar' | 'Multan' | 'Faisalabad';
  currency: 'PKR' | 'USD';
  ratesDate: string;
  breakdown: CostBreakdown;
  totalEstimatedCostPKR: number;
  costPerSqFtPKR: number;
  scenarioMinPKR: number;
  scenarioTypicalPKR: number;
  scenarioMaxPKR: number;
  notes: string[];
  createdAt: string;
}

export interface DesignTemplate {
  id: string;
  name: string;
  category: string;
  plotCategory: PlotPreset;
  plotDimensions: string;
  areaSqFt: number;
  bedrooms: number;
  bathrooms: number;
  floors: number;
  style: ArchitecturalStyle;
  budgetPKR: number;
  description: string;
  features: string[];
  floorPlanSvgType: '5_marla_modern' | '10_marla_luxury' | '1_kanal_estate' | '7_marla_compact';
  isFavorite?: boolean;
  published: boolean;
}

export interface AppNotification {
  id: string;
  userId: string;
  title: string;
  message: string;
  type: 'generation' | 'review' | 'estimate' | 'system';
  timestamp: string;
  read: boolean;
  link?: string;
}

export interface AuditLog {
  id: string;
  timestamp: string;
  userName: string;
  userRole: UserRole;
  action: string;
  target: string;
  ipAddress: string;
  status: 'success' | 'warning' | 'security_event';
}

// ---------------------------------------------------------------------------
// Section A & B: Architectural Input & Mandatory Prompt Compilation
// ---------------------------------------------------------------------------

export interface ArchitecturalPromptSections {
  siteAndPlot: {
    dimensions: string;
    widthFt: number;
    lengthFt: number;
    orientation: string;
    city: string;
    society?: string;
    roadDirection?: string;
    cornerPlot?: boolean;
    northDirection?: string;
    access?: string;
  };
  buildingConfiguration: {
    floors: number;
    totalCoveredAreaSqFt: number;
    structureType: string;
    basementSupported: boolean;
    mumtyRooftop: boolean;
  };
  floorRequirements: Array<{
    floorNumber: number;
    floorName: string;
    rooms: string[];
    notes?: string;
  }>;
  roomSchedule: Array<{
    id: string;
    name: string;
    dimensions: string;
    floor: string;
    attachedBath: boolean;
    notes?: string;
  }>;
  doorsAndWindows: {
    doorSpecs: string;
    windowSpecs: string;
    glazingType: string;
    circulationNotes: string;
  };
  privacyAndCirculation: {
    separateGuestAccess: boolean;
    servantAccess: boolean;
    familyPrivacyShield: boolean;
    doubleHeightFoyer: boolean;
    details: string;
  };
  parking: {
    capacityCars: number;
    porchType: string;
    notes?: string;
  };
  ventilationAndLighting: {
    otsCourtyards: boolean;
    crossVentilation: boolean;
    naturalLightOrientation: string;
  };
  architecturalStyle: ArchitecturalStyle;
  applicableBuildingBylaws: string[];
  budgetAndSpecialRequirements: {
    budgetTier: 'economical' | 'balanced' | 'luxury';
    estimatedBudgetPKR: number;
    specialRequirements: string;
  };
}

export interface PromptConflictAlert {
  id: string;
  section: keyof ArchitecturalPromptSections | 'general';
  severity: 'warning' | 'error';
  title: string;
  description: string;
  suggestedFix: string;
}

export interface CompiledArchitecturalPrompt {
  id: string;
  projectId?: string;
  version: number;
  originalInputMethod: 'prompt' | 'interview';
  originalRawInput: string;
  interviewAnswersRecord?: Record<string, string>;
  sections: ArchitecturalPromptSections;
  compiledPromptText: string;
  detectedConflicts: PromptConflictAlert[];
  missingRequirements: string[];
  isUserApproved: boolean;
  userApprovalTimestamp?: string;
  approvalSignoffName?: string;
  status: 'draft' | 'ready_for_review' | 'approved' | 'submitted_for_generation';
  createdAt: string;
  updatedAt: string;
}

export interface InterviewQuestionItem {
  id: string;
  category: 'plot' | 'building' | 'rooms' | 'dimensions' | 'bathrooms' | 'kitchens' | 'parking' | 'privacy' | 'ventilation' | 'style' | 'budget' | 'special';
  question: string;
  whyExplanation: string;
  required: boolean;
  responseType: 'text' | 'selectable' | 'dimensions' | 'number';
  presetOptions?: Array<{ label: string; value: string; description?: string }>;
  placeholder?: string;
  answerTemplate?: string;
}

export interface InterviewSessionData {
  id: string;
  startedAt: string;
  lastSavedAt: string;
  currentStepIndex: number;
  answers: Record<string, string>;
  skippedIds: string[];
  conversationLog: Array<{
    role: 'architect' | 'user';
    text: string;
    timestamp: string;
  }>;
  isComplete: boolean;
}

// ---------------------------------------------------------------------------
// Section C: Role-Tailored Saved Designs
// ---------------------------------------------------------------------------

export type SavedDesignCategory =
  // Homeowner
  | 'architectural_project'
  | 'favorite_template'
  | 'floor_plan_2d'
  | 'model_3d'
  | 'elevation'
  | 'approved_prompt'
  // Architect
  | 'client_design'
  | 'technical_drawing'
  | 'reviewed_design'
  | 'cad_revision'
  | 'approved_plan'
  // Contractor
  | 'approved_drawing'
  | 'boq_document'
  | 'material_estimate'
  | 'construction_report'
  // Administrator
  | 'saved_template'
  | 'dataset_version'
  | 'system_report'
  | 'config_snapshot';

export interface SavedDesignRecord {
  id: string;
  projectId: string;
  projectTitle: string;
  roleType: UserRole;
  ownerId: string;
  ownerName: string;
  category: SavedDesignCategory;
  name: string;
  version: number;
  plotSizeSummary: string;
  assumptions?: string[];
  coveredAreaSqFt: number;
  thumbnail: string;
  tags: string[];
  isFavorite: boolean;
  status: 'draft' | 'under_review' | 'approved' | 'archived';
  accessPermissions: Array<{
    userId: string;
    userName: string;
    role: UserRole;
    permission: 'view' | 'edit' | 'admin';
  }>;
  versionHistory: Array<{
    version: number;
    updatedAt: string;
    updatedBy: string;
    notes: string;
  }>;
  exportFormatsAvailable: ('dxf' | 'dwg' | 'pdf' | 'svg' | 'blend' | 'boq_xlsx')[];
  dataSnapshot: any;
  createdAt: string;
  updatedAt: string;
}

// ---------------------------------------------------------------------------
// Section D: ArchiCraft Professional Marketplace
// ---------------------------------------------------------------------------

export type MarketplaceCategory =
  | 'pcatp_architect'
  | 'contractor'
  | 'builder'
  | 'civil_engineer'
  | 'structural_engineer'
  | 'electrical_engineer'
  | 'interior_designer'
  | 'material_supplier'
  | 'other';

export interface MarketplaceProfessional {
  id: string;
  name: string;
  category: MarketplaceCategory;
  pcatpRegistrationNumber?: string;
  firmName: string;
  avatar: string;
  city: string;
  experienceYears: number;
  rating: number;
  reviewCount: number;
  verified: boolean;
  verificationBadgeType: 'pcatp_verified' | 'pec_verified' | 'certified_builder' | 'trusted_vendor';
  specializations: string[];
  bio: string;
  hourlyRatePKR?: number;
  startingProjectCostPKR?: number;
  contactEmail: string;
  contactPhone: string;
  address: string;
  portfolio: Array<{
    id: string;
    title: string;
    category: string;
    imageUrl: string;
    description: string;
    completionYear: string;
    plotSize?: string;
  }>;
  reviews: Array<{
    id: string;
    authorName: string;
    authorRole: string;
    rating: number;
    date: string;
    comment: string;
    projectTitle?: string;
  }>;
}

export interface ServiceRequest {
  id: string;
  fromUserId: string;
  fromUserName: string;
  toProfessionalId: string;
  toProfessionalName: string;
  projectId?: string;
  projectTitle?: string;
  category: MarketplaceCategory;
  serviceType: string;
  status: 'pending' | 'quote_received' | 'consultation_scheduled' | 'assigned' | 'completed' | 'declined';
  scopeDescription: string;
  budgetPKR: number;
  preferredTimeline: string;
  attachments?: string[];
  createdAt: string;
  updatedAt: string;
}

export interface Quotation {
  id: string;
  serviceRequestId: string;
  professionalId: string;
  professionalName: string;
  totalAmountPKR: number;
  estimatedDurationWeeks: number;
  costBreakdown: Array<{ item: string; costPKR: number }>;
  termsAndConditions: string;
  validUntil: string;
  status: 'pending' | 'accepted' | 'rejected';
  createdAt: string;
}

export interface ConsultationSession {
  id: string;
  serviceRequestId?: string;
  homeownerId: string;
  homeownerName: string;
  professionalId: string;
  professionalName: string;
  scheduledDate: string;
  scheduledTime: string;
  format: 'virtual_video' | 'phone_call' | 'site_visit' | 'in_office';
  meetingLink?: string;
  status: 'confirmed' | 'rescheduled' | 'completed' | 'cancelled';
  agenda: string;
}

// ---------------------------------------------------------------------------
// Section E: Real Messaging and Chat System
// ---------------------------------------------------------------------------

export type MessageAttachmentType =
  | 'image'
  | 'pdf'
  | 'dxf_blueprint'
  | 'floor_plan_preview'
  | 'project_link'
  | 'boq_spreadsheet';

export interface MessageAttachment {
  type: MessageAttachmentType;
  fileName: string;
  fileUrl: string;
  fileSizeBytes?: number;
  thumbnailUrl?: string;
  projectId?: string;
  designId?: string;
}

export interface ChatMessage {
  id: string;
  conversationId: string;
  senderId: string;
  senderName: string;
  senderRole: UserRole;
  senderAvatar?: string;
  content: string;
  timestamp: string;
  isRead: boolean;
  attachment?: MessageAttachment;
}

export interface ConversationThread {
  id: string;
  type: 'direct' | 'project_discussion' | 'consultation' | 'marketplace_inquiry';
  title: string;
  participantIds: string[];
  participants: Array<{
    id: string;
    name: string;
    role: UserRole;
    avatar?: string;
    firmName?: string;
    isOnline?: boolean;
  }>;
  projectId?: string;
  projectTitle?: string;
  lastMessage?: {
    content: string;
    timestamp: string;
    senderId: string;
    isRead: boolean;
  };
  unreadCount: number;
  isBlocked?: boolean;
  createdAt: string;
  updatedAt: string;
}

