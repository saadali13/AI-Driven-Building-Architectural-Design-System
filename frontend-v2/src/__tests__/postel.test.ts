import { describe, expect, it } from 'vitest';
import {
  normalizeCnic,
  normalizeEmail,
  normalizePhone,
  parsePlotInput,
  parsePkrAmount,
  trimInput,
} from '../utils/postel';

describe('Postel normaliser utility', () => {
  describe('parsePlotInput', () => {
    it('parses compact 40x68 into dimensions and marla summary', () => {
      const res = parsePlotInput('40x68');
      expect(res.ok).toBe(true);
      expect(res.widthFt).toBe(40);
      expect(res.lengthFt).toBe(68);
      expect(res.summary).toBe('40 ft x 68 ft, about 12 marla');
    });

    it('parses spaced 40 x 68', () => {
      const res = parsePlotInput('  40 x 68  ');
      expect(res.ok).toBe(true);
      expect(res.normalized).toBe('40x68');
    });

    it("parses quoted feet 40'x68'", () => {
      const res = parsePlotInput("40'x68'");
      expect(res.ok).toBe(true);
      expect(res.widthFt).toBe(40);
      expect(res.lengthFt).toBe(68);
    });

    it('parses Unicode multiplication sign 40×68', () => {
      const res = parsePlotInput('40×68');
      expect(res.ok).toBe(true);
      expect(res.widthFt).toBe(40);
      expect(res.lengthFt).toBe(68);
    });

    it('parses "40 by 68"', () => {
      const res = parsePlotInput('40 by 68');
      expect(res.ok).toBe(true);
      expect(res.widthFt).toBe(40);
      expect(res.lengthFt).toBe(68);
    });

    it('parses "12 marla" into standard 40x68 dimensions', () => {
      const res = parsePlotInput('12 marla');
      expect(res.ok).toBe(true);
      expect(res.widthFt).toBe(40);
      expect(res.lengthFt).toBe(68);
      expect(res.summary).toContain('40 ft x 68 ft');
    });

    it('parses "1 kanal" into standard 50x90 dimensions', () => {
      const res = parsePlotInput('1 kanal');
      expect(res.ok).toBe(true);
      expect(res.widthFt).toBe(50);
      expect(res.lengthFt).toBe(90);
      expect(res.summary).toContain('1 kanal');
    });

    it('gives an explanatory error (never just "invalid") for bad plot text', () => {
      const res = parsePlotInput('big corner');
      expect(res.ok).toBe(false);
      expect(res.error).toContain('Could not understand');
      expect(res.error).toContain('40x68');
    });
  });

  describe('normalizePhone', () => {
    it('accepts +92 format with spaces', () => {
      const res = normalizePhone('+92 300 1234567');
      expect(res.ok).toBe(true);
      expect(res.value).toBe('+923001234567');
      expect(res.display).toBe('+92 300 1234567');
    });

    it('accepts 0092 format with dashes', () => {
      const res = normalizePhone('0092-321-7654321');
      expect(res.ok).toBe(true);
      expect(res.value).toBe('+923217654321');
    });

    it('accepts local 03xx format with spaces or dashes', () => {
      const res = normalizePhone('0333-4455667');
      expect(res.ok).toBe(true);
      expect(res.display).toBe('+92 333 4455667');
    });

    it('explains digit count when phone is incomplete', () => {
      const res = normalizePhone('0300123');
      expect(res.ok).toBe(false);
      expect(res.error).toContain('6 local digits');
      expect(res.error).toContain('10 digits');
    });
  });

  describe('normalizeCnic', () => {
    it('accepts CNIC with dashes', () => {
      const res = normalizeCnic('35202-1234567-1');
      expect(res.ok).toBe(true);
      expect(res.value).toBe('35202-1234567-1');
    });

    it('accepts CNIC without dashes and formats it', () => {
      const res = normalizeCnic('3520212345671');
      expect(res.ok).toBe(true);
      expect(res.value).toBe('35202-1234567-1');
    });

    it('explains how many digits were read on wrong CNIC length', () => {
      const res = normalizeCnic('35202-12345');
      expect(res.ok).toBe(false);
      expect(res.error).toContain('Read 10 digits');
      expect(res.error).toContain('13 digits');
    });
  });

  describe('parsePkrAmount', () => {
    it('parses comma-separated PKR amounts', () => {
      const res = parsePkrAmount('PKR 1,500,000');
      expect(res.ok).toBe(true);
      expect(res.amount).toBe(1_500_000);
    });

    it('parses "lakh" words', () => {
      const res = parsePkrAmount('8.5 lakh');
      expect(res.ok).toBe(true);
      expect(res.amount).toBe(850_000);
    });

    it('parses "crore" words', () => {
      const res = parsePkrAmount('1.2 crore');
      expect(res.ok).toBe(true);
      expect(res.amount).toBe(12_000_000);
    });

    it('explains how to fix unparseable PKR amounts', () => {
      const res = parsePkrAmount('ten');
      expect(res.ok).toBe(false);
      expect(res.error).toContain('8.5 lakh');
    });
  });

  describe('normalizeEmail & trimInput', () => {
    it('trims and lowercases email', () => {
      const res = normalizeEmail('  Ayesha.Khan@Home.PK  ');
      expect(res.ok).toBe(true);
      expect(res.value).toBe('ayesha.khan@home.pk');
    });

    it('explains missing domain in malformed email', () => {
      const res = normalizeEmail('ayesha@home');
      expect(res.ok).toBe(false);
      expect(res.error).toContain('incomplete');
    });

    it('trims pasted text cleanly', () => {
      expect(trimInput('   35x65 modern house   \n')).toBe('35x65 modern house');
    });
  });
});
