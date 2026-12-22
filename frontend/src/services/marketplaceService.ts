import {
  MarketplaceProfessional,
  ServiceRequest,
  Quotation,
  ConsultationSession,
  MarketplaceCategory,
} from '../types';

const STORAGE_KEY_PROFESSIONALS = 'archicraft_marketplace_professionals';
const STORAGE_KEY_REQUESTS = 'archicraft_service_requests';
const STORAGE_KEY_QUOTATIONS = 'archicraft_quotations';
const STORAGE_KEY_CONSULTATIONS = 'archicraft_consultations';

export const INITIAL_MARKETPLACE_PROFESSIONALS: MarketplaceProfessional[] = [
  {
    id: 'prof_arch_01',
    name: 'Ar. Tariq Mansoor, PCATP',
    category: 'pcatp_architect',
    pcatpRegistrationNumber: 'A-04821/PCATP',
    firmName: 'Studio Mansoor & Associates',
    avatar: 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=400&q=80',
    city: 'Islamabad',
    experienceYears: 16,
    rating: 4.9,
    reviewCount: 38,
    verified: true,
    verificationBadgeType: 'pcatp_verified',
    specializations: ['Pakistani Residential Villas', 'CDA Bylaw Approval Plans', 'Modern Cantilever Architecture', 'Spanish Villa Estates'],
    bio: 'Senior Chartered Architect registered with Pakistan Council of Architects and Town Planners (PCATP). Over 16 years specializing in luxury 10 Marla and 1 Kanal residential villas across DHA, Bahria Town, and CDA sectors.',
    hourlyRatePKR: 8500,
    startingProjectCostPKR: 120000,
    contactEmail: 'tariq@mansoorarchitects.pk',
    contactPhone: '+92 300 5144892',
    address: 'Executive Heights, F-10 Markaz, Islamabad',
    portfolio: [
      {
        id: 'port_01',
        title: '1 Kanal Contemporary Cantilever Villa',
        category: 'Residential',
        imageUrl: 'https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=800&q=80',
        description: 'Double-storey residence in DHA Phase 2 with floor-to-ceiling double glazing, central landscaped OTS lightwell, and floating cantilever porch.',
        completionYear: '2025',
        plotSize: '1 Kanal (50x90 ft)',
      },
      {
        id: 'port_02',
        title: '10 Marla Minimalist Spanish Residence',
        category: 'Residential',
        imageUrl: 'https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?auto=format&fit=crop&w=800&q=80',
        description: 'Modernized Spanish elevation with terracotta tiled eaves, classical arches, and double-height entrance lounge.',
        completionYear: '2024',
        plotSize: '10 Marla (35x65 ft)',
      },
      {
        id: 'port_03',
        title: '5 Marla Triple-Storey Urban House',
        category: 'Compact Urban',
        imageUrl: 'https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=800&q=80',
        description: 'High-density urban layout featuring 4 suites, basement home-theatre, and panoramic rooftop barbecue garden.',
        completionYear: '2025',
        plotSize: '5 Marla (25x45 ft)',
      },
    ],
    reviews: [
      {
        id: 'rev_01',
        authorName: 'Brig. (R) Haroon Rashid',
        authorRole: 'Homeowner, DHA Phase 5',
        rating: 5,
        date: '2026-01-14',
        comment: 'Ar. Tariq Mansoor transformed our 1 Kanal plot plan into a masterpiece. His working drawings passed CDA scrutiny on the first submission without a single revision!',
        projectTitle: '1 Kanal Luxury Villa',
      },
      {
        id: 'rev_02',
        authorName: 'Engr. Waleed Qureshi',
        authorRole: 'Property Developer',
        rating: 4.8,
        date: '2025-11-20',
        comment: 'Great eye for structural circulation and natural lighting OTS shafts. Highly recommended for any homeowner in twin cities.',
        projectTitle: '10 Marla Model House',
      },
    ],
  },
  {
    id: 'prof_arch_02',
    name: 'Ar. Ayesha Jahangir, PCATP',
    category: 'pcatp_architect',
    pcatpRegistrationNumber: 'A-05912/PCATP',
    firmName: 'CraftLine Architecture & Interiors',
    avatar: 'https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?auto=format&fit=crop&w=400&q=80',
    city: 'Lahore',
    experienceYears: 11,
    rating: 4.95,
    reviewCount: 42,
    verified: true,
    verificationBadgeType: 'pcatp_verified',
    specializations: ['LDA Bylaws', 'Biophilic Residential Design', 'Brick & Timber Facades', 'Interior Architecture'],
    bio: 'Principal Architect at CraftLine. Specializing in warm contemporary brick aesthetics, interior spatial optimization, and high-efficiency ventilation for Lahore residential climate.',
    hourlyRatePKR: 7500,
    startingProjectCostPKR: 95000,
    contactEmail: 'ayesha@craftline.pk',
    contactPhone: '+92 321 8452109',
    address: 'Gulberg III, MM Alam Road, Lahore',
    portfolio: [
      {
        id: 'port_04',
        title: '10 Marla Traditional Brick Courtyard Home',
        category: 'Residential',
        imageUrl: 'https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=800&q=80',
        description: 'Exposed clay brickwork with wooden screening louvers, private family courtyard, and rooftop organic terrace.',
        completionYear: '2025',
        plotSize: '10 Marla (35x65 ft)',
      },
    ],
    reviews: [
      {
        id: 'rev_03',
        authorName: 'Mian Zubair Farooq',
        authorRole: 'Homeowner, Gulberg Lahore',
        rating: 5,
        date: '2026-02-02',
        comment: 'Ayesha listened to all our joint-family needs and delivered an exceptional floor plan with dual kitchen zoning.',
      },
    ],
  },
  {
    id: 'prof_cont_01',
    name: 'Haji Aslam Chaudhry (C&B)',
    category: 'contractor',
    firmName: 'Al-Madina Construction & Builders',
    avatar: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=400&q=80',
    city: 'Rawalpindi / Islamabad',
    experienceYears: 22,
    rating: 4.85,
    reviewCount: 56,
    verified: true,
    verificationBadgeType: 'certified_builder',
    specializations: ['Grey Structure Execution', 'Turnkey House Construction', 'RCC Foundation & Slab', 'A+ Grade Material Sourcing'],
    bio: 'Grade-A building contractor with over 22 years in high-precision residential construction. Built over 90 villas in Bahria Town, DHA, and Naval Anchorage. Guaranteed compliance with structural CAD drawings.',
    hourlyRatePKR: 5000,
    startingProjectCostPKR: 4500000,
    contactEmail: 'almadina.builders@gmail.com',
    contactPhone: '+92 333 5192840',
    address: 'Plot 44, Sector C, Commercial Area, Bahria Town Phase 4, Rawalpindi',
    portfolio: [
      {
        id: 'port_05',
        title: '1 Kanal Grey Structure Turnkey Execution',
        category: 'Construction',
        imageUrl: 'https://images.unsplash.com/photo-1541888946425-d0fbb186156a?auto=format&fit=crop&w=800&q=80',
        description: 'Complete grey structure with Mughal Grade-60 steel, Bestway OPC cement, and underground water reservoir.',
        completionYear: '2025',
        plotSize: '1 Kanal (50x90 ft)',
      },
    ],
    reviews: [
      {
        id: 'rev_04',
        authorName: 'Dr. Sameer Alam',
        authorRole: 'Homeowner, Bahria Phase 7',
        rating: 5,
        date: '2026-01-20',
        comment: 'Delivered the grey structure 3 weeks ahead of schedule with zero material wastage. Very honest contractor.',
      },
    ],
  },
  {
    id: 'prof_eng_01',
    name: 'Engr. Shahbaz Khan, PEC',
    category: 'structural_engineer',
    firmName: 'Alpha Structural Engineering Consultants',
    avatar: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=400&q=80',
    city: 'Islamabad',
    experienceYears: 14,
    rating: 4.9,
    reviewCount: 29,
    verified: true,
    verificationBadgeType: 'pec_verified',
    specializations: ['Seismic Zone-2B/3 Analysis', 'ETABS Column/Beam Detailing', 'Cantilever Slab Stability', 'Soil Bearing Verification'],
    bio: 'Pakistan Engineering Council (PEC) certified professional structural engineer. Provides vetted structural drawing packages, rebar schedules, and municipality vetting stamps.',
    hourlyRatePKR: 6000,
    startingProjectCostPKR: 45000,
    contactEmail: 'shahbaz@alphastruct.pk',
    contactPhone: '+92 345 5581290',
    address: 'Blue Area, Jinnah Avenue, Islamabad',
    portfolio: [],
    reviews: [],
  },
  {
    id: 'prof_int_01',
    name: 'Sarah Naveed Interiors',
    category: 'interior_designer',
    firmName: 'Sarah Naveed Design Atelier',
    avatar: 'https://images.unsplash.com/photo-1580489944761-15a19d654956?auto=format&fit=crop&w=400&q=80',
    city: 'Karachi / Lahore',
    experienceYears: 9,
    rating: 4.88,
    reviewCount: 31,
    verified: true,
    verificationBadgeType: 'trusted_vendor',
    specializations: ['Modern False Ceilings', 'Show Kitchen & Island Design', 'Custom Joinery & Media Walls', 'Ambient Architectural Lighting'],
    bio: 'Bespoke interior architecture firm turning 2D floor plans into breathtaking luxury residential living spaces with 3D photorealistic renderings.',
    hourlyRatePKR: 7000,
    startingProjectCostPKR: 80000,
    contactEmail: 'sarah@snatelier.com',
    contactPhone: '+92 302 8299104',
    address: 'Bukhari Commercial, Phase 6 DHA, Karachi',
    portfolio: [],
    reviews: [],
  },
  {
    id: 'prof_sup_01',
    name: 'Pak BuildMart & Steel Emporium',
    category: 'material_supplier',
    firmName: 'Pak BuildMart Pvt Ltd',
    avatar: 'https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=400&q=80',
    city: 'All Pakistan (Lahore, Isb, Khi)',
    experienceYears: 18,
    rating: 4.75,
    reviewCount: 64,
    verified: true,
    verificationBadgeType: 'trusted_vendor',
    specializations: ['Mughal & Amreli Deformed Steel (Grade 60)', 'Bestway / Maple Leaf OPC Cement', 'Awal Bricks Direct Kiln', 'Chenab Sand & Margalla Crush'],
    bio: 'Direct mill-to-site supplier of premium construction materials with transparent invoice weighing and real-time mill test certificates.',
    hourlyRatePKR: 0,
    startingProjectCostPKR: 200000,
    contactEmail: 'orders@pakbuildmart.com',
    contactPhone: '+92 42 35781190',
    address: 'Main Ferozepur Road, Lahore',
    portfolio: [],
    reviews: [],
  },
];

class MarketplaceService {
  private getStorage<T>(key: string, fallback: T): T {
    try {
      const data = localStorage.getItem(key);
      if (data) return JSON.parse(data);
    } catch (e) {
      console.warn(`Failed to read from localStorage ${key}:`, e);
    }
    return fallback;
  }

  private setStorage<T>(key: string, data: T): void {
    try {
      localStorage.setItem(key, JSON.stringify(data));
    } catch (e) {
      console.warn(`Failed to write to localStorage ${key}:`, e);
    }
  }

  // Professionals
  getProfessionals(category?: MarketplaceCategory, city?: string, searchQuery?: string): MarketplaceProfessional[] {
    let list = this.getStorage<MarketplaceProfessional[]>(
      STORAGE_KEY_PROFESSIONALS,
      INITIAL_MARKETPLACE_PROFESSIONALS
    );

    if (category) {
      list = list.filter((p) => p.category === category);
    }
    if (city && city !== 'All') {
      list = list.filter((p) => p.city.toLowerCase().includes(city.toLowerCase()));
    }
    if (searchQuery && searchQuery.trim()) {
      const q = searchQuery.toLowerCase().trim();
      list = list.filter(
        (p) =>
          p.name.toLowerCase().includes(q) ||
          p.firmName.toLowerCase().includes(q) ||
          p.specializations.some((s) => s.toLowerCase().includes(q)) ||
          p.bio.toLowerCase().includes(q)
      );
    }
    return list;
  }

  getProfessionalById(id: string): MarketplaceProfessional | undefined {
    const list = this.getProfessionals();
    return list.find((p) => p.id === id);
  }

  // Service Requests
  getServiceRequests(userId?: string, professionalId?: string): ServiceRequest[] {
    let requests = this.getStorage<ServiceRequest[]>(STORAGE_KEY_REQUESTS, []);
    if (userId) {
      requests = requests.filter((r) => r.fromUserId === userId);
    }
    if (professionalId) {
      requests = requests.filter((r) => r.toProfessionalId === professionalId);
    }
    return requests;
  }

  createServiceRequest(request: Omit<ServiceRequest, 'id' | 'createdAt' | 'updatedAt' | 'status'>): ServiceRequest {
    const requests = this.getServiceRequests();
    const newRequest: ServiceRequest = {
      ...request,
      id: `req_${Date.now()}_${Math.random().toString(36).substr(2, 6)}`,
      status: 'pending',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    requests.unshift(newRequest);
    this.setStorage(STORAGE_KEY_REQUESTS, requests);
    return newRequest;
  }

  updateServiceRequestStatus(requestId: string, status: ServiceRequest['status']): ServiceRequest | null {
    const requests = this.getServiceRequests();
    const target = requests.find((r) => r.id === requestId);
    if (!target) return null;
    target.status = status;
    target.updatedAt = new Date().toISOString();
    this.setStorage(STORAGE_KEY_REQUESTS, requests);
    return target;
  }

  // Quotations
  getQuotations(serviceRequestId?: string): Quotation[] {
    let quotes = this.getStorage<Quotation[]>(STORAGE_KEY_QUOTATIONS, []);
    if (serviceRequestId) {
      quotes = quotes.filter((q) => q.serviceRequestId === serviceRequestId);
    }
    return quotes;
  }

  submitQuotation(quote: Omit<Quotation, 'id' | 'createdAt' | 'status'>): Quotation {
    const quotes = this.getQuotations();
    const newQuote: Quotation = {
      ...quote,
      id: `quot_${Date.now()}`,
      status: 'pending',
      createdAt: new Date().toISOString(),
    };
    quotes.unshift(newQuote);
    this.setStorage(STORAGE_KEY_QUOTATIONS, quotes);
    this.updateServiceRequestStatus(quote.serviceRequestId, 'quote_received');
    return newQuote;
  }

  // Consultations
  getConsultations(userId?: string): ConsultationSession[] {
    let consultations = this.getStorage<ConsultationSession[]>(STORAGE_KEY_CONSULTATIONS, []);
    if (userId) {
      consultations = consultations.filter((c) => c.homeownerId === userId || c.professionalId === userId);
    }
    return consultations;
  }

  scheduleConsultation(consultation: Omit<ConsultationSession, 'id' | 'status'>): ConsultationSession {
    const consultations = this.getConsultations();
    const newSession: ConsultationSession = {
      ...consultation,
      id: `cons_${Date.now()}`,
      status: 'confirmed',
    };
    consultations.unshift(newSession);
    this.setStorage(STORAGE_KEY_CONSULTATIONS, consultations);
    if (consultation.serviceRequestId) {
      this.updateServiceRequestStatus(consultation.serviceRequestId, 'consultation_scheduled');
    }
    return newSession;
  }
}

export const marketplaceService = new MarketplaceService();
