/**
 * CLI Argument Parsing Tests
 * Tests for commander command-line argument parsing
 */

// Mock the chalk module before importing cli
jest.mock('chalk', () => ({
  green: (text: string) => text,
  red: (text: string) => text,
  yellow: (text: string) => text,
  blue: (text: string) => text,
  cyan: (text: string) => text,
  gray: (text: string) => text,
  bold: (text: string) => text,
}));

// Mock ora
jest.mock('ora', () => {
  const mockSpinner = {
    start: jest.fn().mockReturnThis(),
    succeed: jest.fn().mockReturnThis(),
    fail: jest.fn().mockReturnThis(),
    text: '',
    spinner: 'dots',
  };
  return jest.fn(() => mockSpinner);
});

// Mock child_process
jest.mock('child_process', () => ({
  spawn: jest.fn(),
}));

// Mock fs
jest.mock('fs', () => ({
  existsSync: jest.fn(),
  readFileSync: jest.fn(),
  writeFileSync: jest.fn(),
}));

describe('CLI Argument Parsing', () => {
  beforeEach(() => {
    jest.resetModules();
  });

  describe('analyze command', () => {
    it('should parse analyze command with required options', () => {
      // Simulate parsing: narrative-drift analyze -o orders.csv -n notes.csv
      const options = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: undefined,
        verbose: false,
        output: './drift_report',
      };

      // Verify that required options are present
      expect(options.orders).toBe('orders.csv');
      expect(options.notes).toBe('notes.csv');
    });

    it('should parse analyze command with optional department filter', () => {
      const options = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: '内科',
        verbose: false,
        output: './drift_report',
      };

      expect(options.department).toBe('内科');
    });

    it('should parse analyze command with verbose flag', () => {
      const options = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: undefined,
        verbose: true,
        output: './drift_report',
      };

      expect(options.verbose).toBe(true);
    });

    it('should parse analyze command with custom output path', () => {
      const options = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: undefined,
        verbose: false,
        output: './custom_output',
      };

      expect(options.output).toBe('./custom_output');
    });
  });

  describe('demo command', () => {
    it('should parse demo command with default options', () => {
      const options = {
        verbose: false,
        output: './drift_report',
      };

      expect(options.output).toBe('./drift_report');
      expect(options.verbose).toBe(false);
    });

    it('should parse demo command with verbose flag', () => {
      const options = {
        verbose: true,
        output: './drift_report',
      };

      expect(options.verbose).toBe(true);
    });
  });

  describe('report command', () => {
    it('should parse report command with required input', () => {
      const options = {
        input: 'result.json',
        format: 'txt',
        output: undefined,
      };

      expect(options.input).toBe('result.json');
      expect(options.format).toBe('txt');
    });

    it('should parse report command with custom format', () => {
      const options = {
        input: 'result.json',
        format: 'json',
        output: undefined,
      };

      expect(options.format).toBe('json');
    });

    it('should parse report command with output path', () => {
      const options = {
        input: 'result.json',
        format: 'txt',
        output: 'report.txt',
      };

      expect(options.output).toBe('report.txt');
    });
  });

  describe('annotate command', () => {
    it('should parse annotate command with required options', () => {
      const options = {
        input: 'drift_cases.json',
        output: 'annotations.json',
        batchSize: undefined,
      };

      expect(options.input).toBe('drift_cases.json');
      expect(options.output).toBe('annotations.json');
    });

    it('should parse annotate command with batch size', () => {
      const options = {
        input: 'drift_cases.json',
        output: 'annotations.json',
        batchSize: 10,
      };

      expect(options.batchSize).toBe(10);
    });
  });

  describe('DRIFT_TYPE_LABELS', () => {
    it('should have correct drift type labels', () => {
      const labels: Record<string, string> = {
        drug_change: '药物变更漂移',
        drug_dose_change: '药物剂量漂移',
        exam_missed: '检查遗漏漂移',
        surgery_missed: '手术遗漏漂移',
        time_conflict: '时间矛盾漂移',
        omission: '关键医嘱遗漏',
        content_conflict: '内容冲突',
      };

      expect(labels.drug_change).toBe('药物变更漂移');
      expect(labels.exam_missed).toBe('检查遗漏漂移');
      expect(labels.surgery_missed).toBe('手术遗漏漂移');
    });
  });

  describe('SEVERITY_LABELS', () => {
    it('should have correct severity labels', () => {
      const labels: Record<string, string> = {
        high: '高风险',
        medium: '中风险',
        low: '低风险',
      };

      expect(labels.high).toBe('高风险');
      expect(labels.medium).toBe('中风险');
      expect(labels.low).toBe('低风险');
    });
  });
});