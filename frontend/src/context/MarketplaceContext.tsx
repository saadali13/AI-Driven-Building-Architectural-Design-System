import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  MarketplaceProfessional,
  ServiceRequest,
  Quotation,
  ConsultationSession,
  MarketplaceCategory,
} from '../types';
import { marketplaceService } from '../services/marketplaceService';
import { useAuth } from './AuthContext';

interface MarketplaceContextType {
  professionals: MarketplaceProfessional[];
  serviceRequests: ServiceRequest[];
  quotations: Quotation[];
  consultations: ConsultationSession[];
  selectedCategory: MarketplaceCategory | 'all';
  setSelectedCategory: (cat: MarketplaceCategory | 'all') => void;
  selectedCity: string;
  setSelectedCity: (city: string) => void;
  searchQuery: string;
  setSearchQuery: (query: string) => void;
  filteredProfessionals: MarketplaceProfessional[];
  getProfessionalById: (id: string) => MarketplaceProfessional | undefined;
  createServiceRequest: (request: Omit<ServiceRequest, 'id' | 'createdAt' | 'updatedAt' | 'status'>) => ServiceRequest;
  updateServiceRequestStatus: (requestId: string, status: ServiceRequest['status']) => void;
  submitQuotation: (quote: Omit<Quotation, 'id' | 'createdAt' | 'status'>) => Quotation;
  scheduleConsultation: (consultation: Omit<ConsultationSession, 'id' | 'status'>) => ConsultationSession;
  refreshMarketplace: () => void;
}

const MarketplaceContext = createContext<MarketplaceContextType | undefined>(undefined);

export const MarketplaceProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { currentUser } = useAuth();
  const [selectedCategory, setSelectedCategory] = useState<MarketplaceCategory | 'all'>('all');
  const [selectedCity, setSelectedCity] = useState<string>('All');
  const [searchQuery, setSearchQuery] = useState<string>('');

  const [professionals, setProfessionals] = useState<MarketplaceProfessional[]>(() =>
    marketplaceService.getProfessionals()
  );
  const [serviceRequests, setServiceRequests] = useState<ServiceRequest[]>(() =>
    marketplaceService.getServiceRequests()
  );
  const [quotations, setQuotations] = useState<Quotation[]>(() =>
    marketplaceService.getQuotations()
  );
  const [consultations, setConsultations] = useState<ConsultationSession[]>(() =>
    marketplaceService.getConsultations()
  );

  const refreshMarketplace = () => {
    setProfessionals(marketplaceService.getProfessionals());
    setServiceRequests(marketplaceService.getServiceRequests());
    setQuotations(marketplaceService.getQuotations());
    setConsultations(marketplaceService.getConsultations());
  };

  useEffect(() => {
    refreshMarketplace();
  }, [currentUser]);

  const filteredProfessionals = professionals.filter((prof) => {
    const matchesCategory = selectedCategory === 'all' || prof.category === selectedCategory;
    const matchesCity = selectedCity === 'All' || prof.city.toLowerCase().includes(selectedCity.toLowerCase());
    const matchesSearch =
      !searchQuery.trim() ||
      prof.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      prof.firmName.toLowerCase().includes(searchQuery.toLowerCase()) ||
      prof.specializations.some((s) => s.toLowerCase().includes(searchQuery.toLowerCase()));
    return matchesCategory && matchesCity && matchesSearch;
  });

  const getProfessionalById = (id: string) => {
    return professionals.find((p) => p.id === id);
  };

  const createServiceRequest = (
    request: Omit<ServiceRequest, 'id' | 'createdAt' | 'updatedAt' | 'status'>
  ) => {
    const created = marketplaceService.createServiceRequest(request);
    refreshMarketplace();
    return created;
  };

  const updateServiceRequestStatus = (requestId: string, status: ServiceRequest['status']) => {
    marketplaceService.updateServiceRequestStatus(requestId, status);
    refreshMarketplace();
  };

  const submitQuotation = (quote: Omit<Quotation, 'id' | 'createdAt' | 'status'>) => {
    const created = marketplaceService.submitQuotation(quote);
    refreshMarketplace();
    return created;
  };

  const scheduleConsultation = (consultation: Omit<ConsultationSession, 'id' | 'status'>) => {
    const created = marketplaceService.scheduleConsultation(consultation);
    refreshMarketplace();
    return created;
  };

  return (
    <MarketplaceContext.Provider
      value={{
        professionals,
        serviceRequests,
        quotations,
        consultations,
        selectedCategory,
        setSelectedCategory,
        selectedCity,
        setSelectedCity,
        searchQuery,
        setSearchQuery,
        filteredProfessionals,
        getProfessionalById,
        createServiceRequest,
        updateServiceRequestStatus,
        submitQuotation,
        scheduleConsultation,
        refreshMarketplace,
      }}
    >
      {children}
    </MarketplaceContext.Provider>
  );
};

export const useMarketplace = () => {
  const context = useContext(MarketplaceContext);
  if (!context) {
    throw new Error('useMarketplace must be used within a MarketplaceProvider');
  }
  return context;
};
