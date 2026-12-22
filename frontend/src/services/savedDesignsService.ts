import { SavedDesignRecord, UserRole, SavedDesignCategory } from '../types';

const STORAGE_KEY_SAVED_DESIGNS = 'archicraft_saved_designs';

export const INITIAL_SAVED_DESIGNS: SavedDesignRecord[] = [
  // Homeowner
  {
    id: 'des_home_01',
    projectId: 'proj_demo_10m',
    projectTitle: '10 Marla Modern Cantilever Villa',
    roleType: 'customer',
    ownerId: 'usr_customer_demo',
    ownerName: 'Malik Zeeshan',
    category: 'architectural_project',
    name: '10 Marla Modern Cantilever Villa - Master Plan',
    version: 2,
    plotSizeSummary: '10 Marla (35 x 65 ft)',
    coveredAreaSqFt: 3850,
    thumbnail: 'https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=600&q=80',
    tags: ['10 Marla', 'Double Storey', '4 Beds', 'Cantilever'],
    isFavorite: true,
    status: 'approved',
    accessPermissions: [
      { userId: 'usr_customer_demo', userName: 'Malik Zeeshan', role: 'customer', permission: 'admin' },
      { userId: 'prof_arch_01', userName: 'Ar. Tariq Mansoor', role: 'architect', permission: 'edit' },
    ],
    versionHistory: [
      { version: 1, updatedAt: '2026-01-10T10:00:00Z', updatedBy: 'AI Engine', notes: 'Initial AI procedural compilation from user brief' },
      { version: 2, updatedAt: '2026-01-14T14:30:00Z', updatedBy: 'Ar. Tariq Mansoor', notes: 'Enlarged drawing room corridor and aligned car porch column' },
    ],
    exportFormatsAvailable: ['dxf', 'dwg', 'pdf', 'svg', 'blend', 'boq_xlsx'],
    dataSnapshot: {
      plotWidthFt: 35,
      plotLengthFt: 65,
      floors: 2,
      bedrooms: 4,
      bathrooms: 5,
      style: 'Modern Contemporary',
      budgetPKR: 19500000,
    },
    createdAt: '2026-01-10T10:00:00Z',
    updatedAt: '2026-01-14T14:30:00Z',
  },
  {
    id: 'des_home_02',
    projectId: 'proj_demo_5m',
    projectTitle: '5 Marla Spanish Hacienda',
    roleType: 'customer',
    ownerId: 'usr_customer_demo',
    ownerName: 'Malik Zeeshan',
    category: 'favorite_template',
    name: '5 Marla Spanish Hacienda Template',
    version: 1,
    plotSizeSummary: '5 Marla (25 x 45 ft)',
    coveredAreaSqFt: 1950,
    thumbnail: 'https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?auto=format&fit=crop&w=600&q=80',
    tags: ['5 Marla', 'Spanish', 'Compact', '3 Beds'],
    isFavorite: true,
    status: 'draft',
    accessPermissions: [
      { userId: 'usr_customer_demo', userName: 'Malik Zeeshan', role: 'customer', permission: 'admin' },
    ],
    versionHistory: [
      { version: 1, updatedAt: '2026-01-18T12:00:00Z', updatedBy: 'Malik Zeeshan', notes: 'Saved from Architectural Templates catalog' },
    ],
    exportFormatsAvailable: ['pdf', 'svg'],
    dataSnapshot: {
      plotWidthFt: 25,
      plotLengthFt: 45,
      floors: 2,
      bedrooms: 3,
      bathrooms: 3,
      style: 'Spanish Villa',
      budgetPKR: 10500000,
    },
    createdAt: '2026-01-18T12:00:00Z',
    updatedAt: '2026-01-18T12:00:00Z',
  },

  // Architect
  {
    id: 'des_arch_01',
    projectId: 'proj_demo_10m',
    projectTitle: '10 Marla Cantilever Villa - Client: Malik Zeeshan',
    roleType: 'architect',
    ownerId: 'prof_arch_01',
    ownerName: 'Ar. Tariq Mansoor, PCATP',
    category: 'technical_drawing',
    name: 'CDA Scrutiny Submission - Structural & Architectural Working Drawing',
    version: 3,
    plotSizeSummary: '10 Marla (35 x 65 ft)',
    coveredAreaSqFt: 3850,
    thumbnail: 'https://images.unsplash.com/photo-1503387762-592deb58ef4e?auto=format&fit=crop&w=600&q=80',
    tags: ['Client Project', 'CDA Compliance', 'CAD Working Drawings', 'AIA Standards'],
    isFavorite: true,
    status: 'approved',
    accessPermissions: [
      { userId: 'prof_arch_01', userName: 'Ar. Tariq Mansoor', role: 'architect', permission: 'admin' },
      { userId: 'usr_customer_demo', userName: 'Malik Zeeshan', role: 'customer', permission: 'view' },
    ],
    versionHistory: [
      { version: 1, updatedAt: '2026-01-12T09:00:00Z', updatedBy: 'Ar. Tariq Mansoor', notes: 'Initial CAD draft imported from AI generation' },
      { version: 2, updatedAt: '2026-01-15T15:20:00Z', updatedBy: 'Ar. Tariq Mansoor', notes: 'Bylaw setbacks verified: 7.5ft front, 5ft rear' },
      { version: 3, updatedAt: '2026-01-22T11:45:00Z', updatedBy: 'Ar. Tariq Mansoor', notes: 'Signed off with PCATP stamp ready for submission' },
    ],
    exportFormatsAvailable: ['dxf', 'dwg', 'pdf', 'svg'],
    dataSnapshot: {
      plotWidthFt: 35,
      plotLengthFt: 65,
      floors: 2,
      bylawsPassed: true,
    },
    createdAt: '2026-01-12T09:00:00Z',
    updatedAt: '2026-01-22T11:45:00Z',
  },

  // Contractor
  {
    id: 'des_cont_01',
    projectId: 'proj_demo_10m',
    projectTitle: '10 Marla Cantilever Villa - Construction Execution',
    roleType: 'contractor',
    ownerId: 'prof_cont_01',
    ownerName: 'Haji Aslam Chaudhry (C&B)',
    category: 'boq_document',
    name: 'Verified Bill of Quantities (BOQ) & Material Estimation 2026',
    version: 1,
    plotSizeSummary: '10 Marla (35 x 65 ft)',
    coveredAreaSqFt: 3850,
    thumbnail: 'https://images.unsplash.com/photo-1541888946425-d0fbb186156a?auto=format&fit=crop&w=600&q=80',
    tags: ['BOQ', 'Steel Rebar', 'Bestway Cement', 'Excavation Schedule'],
    isFavorite: true,
    status: 'approved',
    accessPermissions: [
      { userId: 'prof_cont_01', userName: 'Haji Aslam Chaudhry', role: 'contractor', permission: 'admin' },
      { userId: 'usr_customer_demo', userName: 'Malik Zeeshan', role: 'customer', permission: 'view' },
    ],
    versionHistory: [
      { version: 1, updatedAt: '2026-01-24T16:00:00Z', updatedBy: 'Haji Aslam Chaudhry', notes: 'Computed with verified Pakistan 2026 market rates' },
    ],
    exportFormatsAvailable: ['boq_xlsx', 'pdf'],
    dataSnapshot: {
      totalSteelTons: 14.8,
      totalCementBags: 1650,
      totalBricks: 68000,
      totalCostPKR: 19850000,
    },
    createdAt: '2026-01-24T16:00:00Z',
    updatedAt: '2026-01-24T16:00:00Z',
  },

  // Administrator
  {
    id: 'des_admin_01',
    projectId: 'sys_tpl_1k',
    projectTitle: '1 Kanal Presidential Estate Master Template',
    roleType: 'admin',
    ownerId: 'usr_admin',
    ownerName: 'System Administrator',
    category: 'saved_template',
    name: '1 Kanal Triplex Master Template - V3 CAD Dataset',
    version: 4,
    plotSizeSummary: '1 Kanal (50 x 90 ft)',
    coveredAreaSqFt: 6200,
    thumbnail: 'https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=600&q=80',
    tags: ['Dataset V3', 'Standard Template', '1 Kanal', 'Triplex'],
    isFavorite: false,
    status: 'approved',
    accessPermissions: [
      { userId: 'usr_admin', userName: 'Administrator', role: 'admin', permission: 'admin' },
    ],
    versionHistory: [
      { version: 1, updatedAt: '2025-10-01T00:00:00Z', updatedBy: 'System', notes: 'Initial template release' },
      { version: 4, updatedAt: '2026-01-05T00:00:00Z', updatedBy: 'System', notes: 'Calibrated with CDA/LDA bylaw update' },
    ],
    exportFormatsAvailable: ['dxf', 'dwg', 'pdf', 'svg', 'blend'],
    dataSnapshot: {
      category: '1_kanal',
      floors: 3,
      bedrooms: 6,
    },
    createdAt: '2025-10-01T00:00:00Z',
    updatedAt: '2026-01-05T00:00:00Z',
  },
];

class SavedDesignsService {
  private getStorage(): SavedDesignRecord[] {
    try {
      const data = localStorage.getItem(STORAGE_KEY_SAVED_DESIGNS);
      if (data) return JSON.parse(data);
    } catch (e) {
      console.warn('Failed reading saved designs from localStorage:', e);
    }
    return INITIAL_SAVED_DESIGNS;
  }

  private setStorage(designs: SavedDesignRecord[]): void {
    try {
      localStorage.setItem(STORAGE_KEY_SAVED_DESIGNS, JSON.stringify(designs));
    } catch (e) {
      console.warn('Failed writing saved designs to localStorage:', e);
    }
  }

  getDesignsByRole(
    role: UserRole,
    userId?: string,
    filters?: {
      category?: SavedDesignCategory;
      status?: SavedDesignRecord['status'];
      search?: string;
      favoritesOnly?: boolean;
    }
  ): SavedDesignRecord[] {
    let list = this.getStorage();

    // Role-tailored filtering
    if (role === 'customer' && userId) {
      list = list.filter((d) => d.ownerId === userId || d.accessPermissions.some((p) => p.userId === userId));
    } else if (role === 'architect' && userId) {
      list = list.filter(
        (d) =>
          d.roleType === 'architect' ||
          d.ownerId === userId ||
          d.accessPermissions.some((p) => p.userId === userId && p.role === 'architect')
      );
    } else if (role === 'contractor' && userId) {
      list = list.filter(
        (d) =>
          d.roleType === 'contractor' ||
          d.ownerId === userId ||
          d.accessPermissions.some((p) => p.userId === userId && p.role === 'contractor')
      );
    }
    // Admin has access to all records

    if (filters) {
      if (filters.category) {
        list = list.filter((d) => d.category === filters.category);
      }
      if (filters.status) {
        list = list.filter((d) => d.status === filters.status);
      }
      if (filters.favoritesOnly) {
        list = list.filter((d) => d.isFavorite);
      }
      if (filters.search && filters.search.trim()) {
        const q = filters.search.toLowerCase().trim();
        list = list.filter(
          (d) =>
            d.name.toLowerCase().includes(q) ||
            d.projectTitle.toLowerCase().includes(q) ||
            d.tags.some((t) => t.toLowerCase().includes(q))
        );
      }
    }

    return list.sort((a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime());
  }

  getDesignById(id: string): SavedDesignRecord | undefined {
    const list = this.getStorage();
    return list.find((d) => d.id === id);
  }

  toggleFavorite(id: string): boolean {
    const list = this.getStorage();
    const item = list.find((d) => d.id === id);
    if (!item) return false;
    item.isFavorite = !item.isFavorite;
    item.updatedAt = new Date().toISOString();
    this.setStorage(list);
    return item.isFavorite;
  }

  renameDesign(id: string, newName: string): boolean {
    const list = this.getStorage();
    const item = list.find((d) => d.id === id);
    if (!item) return false;
    item.name = newName;
    item.updatedAt = new Date().toISOString();
    this.setStorage(list);
    return true;
  }

  duplicateDesign(id: string, newOwnerId: string, newOwnerName: string): SavedDesignRecord | null {
    const list = this.getStorage();
    const item = list.find((d) => d.id === id);
    if (!item) return null;

    const copy: SavedDesignRecord = {
      ...JSON.parse(JSON.stringify(item)),
      id: `des_${Date.now()}_copy`,
      name: `${item.name} (Copy)`,
      ownerId: newOwnerId,
      ownerName: newOwnerName,
      version: 1,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      versionHistory: [
        {
          version: 1,
          updatedAt: new Date().toISOString(),
          updatedBy: newOwnerName,
          notes: `Duplicated from ${item.name} (v${item.version})`,
        },
      ],
    };

    list.unshift(copy);
    this.setStorage(list);
    return copy;
  }

  archiveDesign(id: string): boolean {
    const list = this.getStorage();
    const item = list.find((d) => d.id === id);
    if (!item) return false;
    item.status = 'archived';
    item.updatedAt = new Date().toISOString();
    this.setStorage(list);
    return true;
  }

  deleteDesign(id: string): boolean {
    let list = this.getStorage();
    const initialLen = list.length;
    list = list.filter((d) => d.id !== id);
    if (list.length === initialLen) return false;
    this.setStorage(list);
    return true;
  }

  restoreVersion(id: string, targetVersion: number): boolean {
    const list = this.getStorage();
    const item = list.find((d) => d.id === id);
    if (!item) return false;
    const historyEntry = item.versionHistory.find((v) => v.version === targetVersion);
    if (!historyEntry) return false;

    item.version = targetVersion;
    item.updatedAt = new Date().toISOString();
    item.versionHistory.push({
      version: targetVersion,
      updatedAt: new Date().toISOString(),
      updatedBy: 'User (Restored)',
      notes: `Restored to version ${targetVersion}`,
    });
    this.setStorage(list);
    return true;
  }

  saveNewDesign(record: Omit<SavedDesignRecord, 'id' | 'createdAt' | 'updatedAt' | 'versionHistory'>): SavedDesignRecord {
    const list = this.getStorage();
    const now = new Date().toISOString();
    const newRecord: SavedDesignRecord = {
      ...record,
      id: `des_${Date.now()}`,
      createdAt: now,
      updatedAt: now,
      versionHistory: [
        {
          version: record.version,
          updatedAt: now,
          updatedBy: record.ownerName,
          notes: 'Initial save to ArchiCraft Design Vault',
        },
      ],
    };
    list.unshift(newRecord);
    this.setStorage(list);
    return newRecord;
  }
}

export const savedDesignsService = new SavedDesignsService();
