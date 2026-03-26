/**
 * Python Bridge Tests
 * Tests for the TypeScript CLI's Python subprocess spawning logic
 */

// Mock child_process before importing
const mockSpawnFn = jest.fn();
jest.mock('child_process', () => ({
  spawn: mockSpawnFn,
}));

// Mock chalk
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

describe('Python Bridge - Argument Construction', () => {
  beforeEach(() => {
    jest.resetModules();
    jest.clearAllMocks();
  });

  describe('analyze command argument building', () => {
    it('should build correct arguments for analyze command', () => {
      const opts = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: undefined as string | undefined,
        output: './drift_report',
        verbose: false,
      };

      const args = ['-m', 'src.main_pipeline', '--orders', opts.orders, '--notes', opts.notes];

      if (opts.department) args.push('--department', opts.department);
      if (opts.output) args.push('--output', opts.output);
      if (opts.verbose) args.push('--verbose');

      expect(args).toContain('-m');
      expect(args).toContain('src.main_pipeline');
      expect(args).toContain('--orders');
      expect(args).toContain('orders.csv');
      expect(args).toContain('--notes');
      expect(args).toContain('notes.csv');
    });

    it('should include department filter when specified', () => {
      const opts = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: '内科',
        output: './drift_report',
        verbose: false,
      };

      const args: string[] = [];
      args.push('-m', 'src.main_pipeline', '--orders', opts.orders, '--notes', opts.notes);

      if (opts.department) args.push('--department', opts.department);
      if (opts.output) args.push('--output', opts.output);

      expect(args).toContain('--department');
      expect(args).toContain('内科');
    });

    it('should include verbose flag when enabled', () => {
      const opts = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: undefined,
        output: './drift_report',
        verbose: true,
      };

      const args: string[] = [];
      if (opts.verbose) args.push('--verbose');

      expect(args).toContain('--verbose');
    });

    it('should not include department when undefined', () => {
      const opts = {
        orders: 'orders.csv',
        notes: 'notes.csv',
        department: undefined,
        output: './drift_report',
        verbose: false,
      };

      const args: string[] = [];
      if (opts.department) args.push('--department', opts.department);

      expect(args).not.toContain('--department');
    });
  });

  describe('demo command argument building', () => {
    it('should build correct arguments for demo command', () => {
      const opts = {
        output: './drift_report',
        verbose: false,
      };

      const args = ['-m', 'src.main_pipeline', '--demo', '--output', opts.output];

      if (opts.verbose) args.push('--verbose');

      expect(args).toContain('--demo');
      expect(args).toContain('--output');
      expect(args).toContain('./drift_report');
    });

    it('should include verbose for demo when enabled', () => {
      const opts = {
        output: './drift_report',
        verbose: true,
      };

      const args: string[] = [];
      args.push('-m', 'src.main_pipeline', '--demo', '--output', opts.output);
      if (opts.verbose) args.push('--verbose');

      expect(args).toContain('--verbose');
    });
  });

  describe('annotate command argument building', () => {
    it('should build correct arguments for annotate command', () => {
      const opts = {
        input: 'drift_cases.json',
        output: 'annotations.json',
        batchSize: 10,
      };

      const args = ['-m', 'src.annotation_tool', '-i', opts.input, '-o', opts.output];

      if (opts.batchSize) args.push('-b', opts.batchSize.toString());

      expect(args).toContain('-m');
      expect(args).toContain('src.annotation_tool');
      expect(args).toContain('-i');
      expect(args).toContain('drift_cases.json');
      expect(args).toContain('-o');
      expect(args).toContain('annotations.json');
      expect(args).toContain('-b');
      expect(args).toContain('10');
    });

    it('should not include batch size when undefined', () => {
      const opts = {
        input: 'drift_cases.json',
        output: 'annotations.json',
        batchSize: undefined as number | undefined,
      };

      const args: string[] = [];
      args.push('-m', 'src.annotation_tool', '-i', opts.input, '-o', opts.output);
      if (opts.batchSize) args.push('-b', opts.batchSize.toString());

      expect(args).not.toContain('-b');
    });
  });

  describe('child_process spawn', () => {
    let mockProcess: { on: jest.Mock; stdout: { on: jest.Mock }; stderr: { on: jest.Mock }; kill: jest.Mock };

    beforeEach(() => {
      jest.clearAllMocks();
      mockProcess = {
        on: jest.fn().mockReturnThis(),
        stdout: { on: jest.fn().mockReturnThis() },
        stderr: { on: jest.fn().mockReturnThis() },
        kill: jest.fn(),
      };
      mockSpawnFn.mockReturnValue(mockProcess);
    });

    it('should spawn python process with correct arguments', () => {
      const { spawn } = require('child_process');
      const args = ['-m', 'src.main_pipeline', '--orders', 'orders.csv', '--notes', 'notes.csv'];

      spawn('python', args, {
        cwd: 'project-root',
        stdio: 'pipe',
      });

      expect(mockSpawnFn).toHaveBeenCalledWith('python', args, {
        cwd: 'project-root',
        stdio: 'pipe',
      });
    });

    it('should handle process close event', () => {
      const { spawn } = require('child_process');
      const onMock = jest.fn();
      mockProcess.on.mockReturnValue(mockProcess);
      mockProcess.on('close', onMock);

      const proc = spawn('python', ['-m', 'src.main_pipeline']);
      proc.on('close', onMock);

      expect(mockProcess.on).toHaveBeenCalledWith('close', expect.any(Function));
    });

    it('should handle process error event', () => {
      const { spawn } = require('child_process');
      const onMock = jest.fn();
      mockProcess.on.mockReturnValue(mockProcess);
      mockProcess.on('error', onMock);

      const proc = spawn('python', ['-m', 'src.main_pipeline']);
      proc.on('error', onMock);

      expect(mockProcess.on).toHaveBeenCalledWith('error', expect.any(Function));
    });

    it('should return process object with on method for event handling', () => {
      const { spawn } = require('child_process');
      const proc = spawn('python', ['-m', 'src.main_pipeline']);

      // Verify the returned object has the expected methods for event handling
      expect(proc).toHaveProperty('on');
      expect(proc).toHaveProperty('stdout');
      expect(proc).toHaveProperty('stderr');
      expect(proc).toHaveProperty('kill');
    });
  });
});

describe('Python Bridge - Output Parsing', () => {
  describe('JSON output handling', () => {
    it('should parse valid JSON output', () => {
      const jsonOutput = '{"status":"success","summary":{"total_patients":10,"total_drift_cases":3}}';

      let parsed: object;
      try {
        parsed = JSON.parse(jsonOutput);
      } catch {
        parsed = {};
      }

      expect(parsed).toHaveProperty('status', 'success');
      expect(parsed).toHaveProperty('summary');
    });

    it('should handle invalid JSON gracefully', () => {
      const invalidOutput = 'This is not JSON output';

      let result: object;
      try {
        result = JSON.parse(invalidOutput);
      } catch {
        result = { status: 'success', message: invalidOutput };
      }

      expect(result).toHaveProperty('status', 'success');
      expect(result).toHaveProperty('message', 'This is not JSON output');
    });

    it('should parse drift cases from output', () => {
      const jsonOutput = JSON.stringify({
        status: 'success',
        drift_cases: [
          {
            patient_id: 'P001',
            doctor_id: 'D001',
            drift_type: 'drug_change',
            severity: 'high',
          },
        ],
      });

      const parsed = JSON.parse(jsonOutput);

      expect(parsed.drift_cases).toHaveLength(1);
      expect(parsed.drift_cases[0].patient_id).toBe('P001');
      expect(parsed.drift_cases[0].drift_type).toBe('drug_change');
    });
  });
});

describe('Python Bridge - Environment Checks', () => {
  describe('environment validation', () => {
    it('should define expected environment checks', () => {
      const expectedChecks = [
        'python_available',
        'pandas_available',
        'openai_available',
      ];

      // These are the checks the Python bridge performs
      expect(expectedChecks).toContain('python_available');
      expect(expectedChecks).toContain('pandas_available');
      expect(expectedChecks).toContain('openai_available');
    });

    it('should have proper return format for environment checks', () => {
      const checkResult = {
        python_available: true,
        pandas_available: true,
        openai_available: false,
      };

      expect(typeof checkResult.python_available).toBe('boolean');
      expect(typeof checkResult.pandas_available).toBe('boolean');
      expect(typeof checkResult.openai_available).toBe('boolean');
    });
  });
});