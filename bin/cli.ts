#!/usr/bin/env node

/**
 * 医嘱-病程记录叙事漂移警报器 CLI
 * Narrative Drift Alert CLI - Entry Point
 */

import { Command } from 'commander';
import * as fs from 'fs';
import * as path from 'path';
import { spawn } from 'child_process';
import chalk from 'chalk';
import ora, { Ora } from 'ora';

// CLI 配色输出
const colors = {
  green: (text: string) => chalk.green(text),
  red: (text: string) => chalk.red(text),
  yellow: (text: string) => chalk.yellow(text),
  blue: (text: string) => chalk.blue(text),
  cyan: (text: string) => chalk.cyan(text),
  gray: (text: string) => chalk.gray(text),
  bold: (text: string) => chalk.bold(text),
};

interface AnalyzeOptions {
  orders: string;
  notes: string;
  department?: string;
  output: string;
  verbose: boolean;
}

interface DemoOptions {
  output: string;
  verbose: boolean;
}

interface ReportOptions {
  input: string;
  format: 'txt' | 'json' | 'html';
  output?: string;
}

interface AnnotateOptions {
  input: string;
  output: string;
  batchSize?: number;
}

const program = new Command();

program
  .name('narrative-drift')
  .description('医嘱-病程记录叙事漂移警报器 - HIS Order vs EMR Progress Note Drift Detection')
  .version('1.0.0');

/**
 * analyze 命令 - 分析漂移
 */
program
  .command('analyze')
  .description('分析医嘱与病程记录之间的叙事漂移')
  .requiredOption('-o, --orders <path>', '医嘱数据文件路径 (CSV/JSON)')
  .requiredOption('-n, --notes <path>', '病程记录文件路径 (CSV/JSON/TXT)')
  .option('-d, --department <dept>', '按科室过滤分析')
  .option('-v, --verbose', '显示详细进度', false)
  .option('--output <path>', '输出报告路径', './drift_report')
  .action(async (options) => {
    const opts = options as unknown as AnalyzeOptions;
    console.log(colors.cyan('\n=== 医嘱-病程记录叙事漂移分析 ===\n'));

    console.log(colors.blue('初始化分析引擎...'));

    if (opts.verbose) {
      console.log(colors.gray(`  医嘱数据: ${opts.orders}`));
      console.log(colors.gray(`  病程记录: ${opts.notes}`));
      console.log(colors.gray(`  输出目录: ${opts.output}`));
      if (opts.department) console.log(colors.gray(`  科室过滤: ${opts.department}`));
      console.log('');
    }

    await runPythonAnalysis(opts);
  });

/**
 * demo 命令 - 使用模拟数据演示
 */
program
  .command('demo')
  .description('使用模拟数据演示完整分析流程')
  .option('-v, --verbose', '显示详细进度', false)
  .option('--output <path>', '输出报告路径', './drift_report')
  .action(async (options) => {
    const opts = options as unknown as DemoOptions;
    console.log(colors.cyan('\n=== 叙事漂移警报器 - 演示模式 ===\n'));

    if (opts.verbose) {
      console.log(colors.gray('  1. 生成模拟医嘱数据'));
      console.log(colors.gray('  2. 生成模拟病程记录'));
      console.log(colors.gray('  3. 运行完整分析流程'));
      console.log(colors.gray('  4. 生成可视化报告\n'));
    }

    await runDemo(opts);
  });

/**
 * report 命令 - 基于已有分析结果生成报告
 */
program
  .command('report')
  .description('基于已有分析结果 JSON 文件生成格式化报告')
  .requiredOption('-i, --input <path>', '分析结果 JSON 文件路径')
  .option('-f, --format <format>', '报告格式: txt, json', 'txt')
  .option('-o, --output <path>', '输出文件路径（默认输出到控制台）')
  .action(async (options) => {
    const opts = options as unknown as ReportOptions;
    console.log(colors.cyan('\n=== 生成漂移报告 ===\n'));

    const spinner = ora({
      text: colors.gray('正在读取分析结果...'),
      spinner: 'dots',
    }).start();

    try {
      // 读取 JSON 文件
      if (!fs.existsSync(opts.input)) {
        spinner.fail(colors.red(`文件不存在: ${opts.input}`));
        process.exit(1);
      }

      const jsonContent = fs.readFileSync(opts.input, 'utf-8');
      const analysisResult = JSON.parse(jsonContent);

      spinner.succeed(colors.green('分析结果读取成功'));

      // 格式化并显示报告
      const report = formatAnalysisResult(analysisResult, opts.format);

      if (opts.output) {
        fs.writeFileSync(opts.output, report, 'utf-8');
        console.log(colors.green(`\n报告已保存到: ${opts.output}`));
      } else {
        console.log('\n' + report);
      }
    } catch (err) {
      spinner.fail(colors.red('报告生成失败'));
      console.error(colors.red(`错误: ${(err as Error).message}`));
      process.exit(1);
    }
  });

/**
 * annotate 命令 - 交互式标注漂移案例
 */
program
  .command('annotate')
  .description('交互式标注漂移案例，用于生成训练数据')
  .requiredOption('-i, --input <path>', '漂移报告 JSON 文件路径（包含 drift_cases）')
  .requiredOption('-o, --output <path>', '标注结果输出文件路径')
  .option('-b, --batch-size <number>', '每批标注的案例数量（默认全部）', undefined)
  .action(async (options) => {
    const opts = options as unknown as AnnotateOptions;
    console.log(colors.cyan('\n=== 漂移分类器训练数据标注工具 ===\n'));

    await runAnnotationTool(opts);
  });

/**
 * 格式化分析结果为可读报告
 */
function formatAnalysisResult(result: any, format: 'txt' | 'json' | 'html'): string {
  if (format === 'json') {
    return JSON.stringify(result, null, 2);
  }

  const lines: string[] = [];
  const separator = '======================================================================';

  // 头部
  lines.push(colors.cyan(separator));
  lines.push(colors.bold('  医嘱-病程记录叙事漂移告警报告'));
  lines.push(colors.cyan(separator));

  // 基本统计
  if (result.summary) {
    lines.push('');
    lines.push(colors.bold('【统计概览】'));
    lines.push(`  分析患者总数：${colors.yellow(result.summary.total_patients || 0)}`);
    lines.push(`  检测到的漂移案例总数：${colors.red(result.summary.total_drift_cases || 0)}`);
  }

  // 按类型统计
  if (result.drift_by_type) {
    lines.push('');
    lines.push(colors.bold('【按类型统计】'));
    for (const [type, count] of Object.entries(result.drift_by_type)) {
      lines.push(`  ${DRIFT_TYPE_LABELS[type as keyof typeof DRIFT_TYPE_LABELS] || type}：${colors.yellow(count as string)} 例`);
    }
  }

  // 按严重程度统计
  if (result.drift_by_severity) {
    lines.push('');
    lines.push(colors.bold('【按严重程度统计】'));
    for (const [severity, count] of Object.entries(result.drift_by_severity)) {
      const sevLabel = SEVERITY_LABELS[severity as keyof typeof SEVERITY_LABELS] || severity;
      const sevColor = severity === 'high' ? colors.red : severity === 'medium' ? colors.yellow : colors.green;
      lines.push(`  ${sevColor(sevLabel)}：${colors.yellow(count as string)} 例`);
    }
  }

  // 漂移案例详情
  if (result.drift_cases && result.drift_cases.length > 0) {
    lines.push('');
    lines.push(colors.bold(`【漂移案例详情】(${result.drift_cases.length} 例)`));
    lines.push('');

    result.drift_cases.forEach((driftCase: any, index: number) => {
      lines.push(colors.cyan(`--- 案例 #${index + 1} ---`));
      lines.push(`  患者ID：${colors.yellow(driftCase.patient_id)}`);
      lines.push(`  医生ID：${colors.yellow(driftCase.doctor_id)}`);
      lines.push(`  漂移类型：${colors.red(DRIFT_TYPE_LABELS[driftCase.drift_type as keyof typeof DRIFT_TYPE_LABELS] || driftCase.drift_type)}`);
      lines.push(`  严重程度：${formatSeverity(driftCase.severity)}`);
      lines.push(`  漂移时间：${colors.gray(driftCase.drift_time)}`);

      if (driftCase.claimed_intent) {
        const intent = driftCase.claimed_intent;
        lines.push(`  声称意图：${intent.intent_text || intent}`);
      }

      if (driftCase.description) {
        lines.push(`  差异描述：${driftCase.description}`);
      }

      if (driftCase.suggested_action) {
        lines.push(`  建议操作：${colors.green(driftCase.suggested_action)}`);
      }

      lines.push('');
    });
  }

  // 生成时间
  lines.push(colors.gray(separator));
  lines.push(colors.gray(`报告生成时间：${new Date().toLocaleString('zh-CN')}`));
  lines.push(colors.gray(separator));

  return lines.join('\n');
}

/**
 * 格式化严重程度
 */
function formatSeverity(severity: string): string {
  const label = SEVERITY_LABELS[severity as keyof typeof SEVERITY_LABELS] || severity;
  switch (severity) {
    case 'high':
      return colors.red(label);
    case 'medium':
      return colors.yellow(label);
    case 'low':
      return colors.green(label);
    default:
      return colors.yellow(label);
  }
}

// 漂移类型中文标签
const DRIFT_TYPE_LABELS: Record<string, string> = {
  drug_change: '药物变更漂移',
  drug_dose_change: '药物剂量漂移',
  exam_missed: '检查遗漏漂移',
  surgery_missed: '手术遗漏漂移',
  time_conflict: '时间矛盾漂移',
  omission: '关键医嘱遗漏',
  content_conflict: '内容冲突',
};

// 严重程度中文标签
const SEVERITY_LABELS: Record<string, string> = {
  high: '高风险',
  medium: '中风险',
  low: '低风险',
};

/**
 * 运行 Python 分析流程
 */
async function runPythonAnalysis(opts: AnalyzeOptions): Promise<void> {
  return new Promise((resolve, reject) => {
    const spinner = ora({
      text: colors.gray('启动 Python 分析引擎...'),
      spinner: 'dots',
    }).start();

    const args = ['-m', 'src.main_pipeline', '--orders', opts.orders, '--notes', opts.notes];

    if (opts.department) args.push('--department', opts.department);
    if (opts.output) args.push('--output', opts.output);
    if (opts.verbose) args.push('--verbose');

    const pythonProcess = spawn('python', args, {
      cwd: path.join(__dirname, '..', '..'),
      stdio: opts.verbose ? 'inherit' : 'pipe',
    });

    let output = '';
    let errorOutput = '';

    if (!opts.verbose) {
      pythonProcess.stdout?.on('data', (data) => {
        output += data.toString();
      });
      pythonProcess.stderr?.on('data', (data) => {
        errorOutput += data.toString();
      });
    }

    pythonProcess.on('close', (code) => {
      if (code === 0) {
        spinner.succeed(colors.green('分析完成！'));

        // 尝试解析 JSON 输出
        if (output && !opts.verbose) {
          try {
            const result = JSON.parse(output);
            displayAnalysisSummary(result);
          } catch {
            console.log(output);
          }
        }

        if (opts.output) {
          console.log(colors.blue(`\n报告输出目录: ${opts.output}`));
        }

        resolve();
      } else {
        spinner.fail(colors.red(`分析失败，退出码: ${code}`));
        if (errorOutput) console.error(colors.red(errorOutput));
        reject(new Error(`Python process exited with code ${code}`));
      }
    });

    pythonProcess.on('error', (err) => {
      spinner.fail(colors.red('启动 Python 进程失败'));
      console.error(colors.red(err.message));
      reject(err);
    });
  });
}

/**
 * 显示分析结果摘要
 */
function displayAnalysisSummary(result: any): void {
  if (result.status === 'success' && result.summary) {
    console.log('');
    console.log(colors.bold('【分析结果摘要】'));
    console.log(`  患者总数：${colors.yellow(result.summary.total_patients || 0)}`);
    console.log(`  漂移案例：${colors.red(result.summary.total_drift_cases || 0)}`);

    if (result.output_files) {
      console.log(colors.green('\n【输出文件】'));
      for (const [type, filePath] of Object.entries(result.output_files)) {
        console.log(`  ${type}：${colors.cyan(filePath as string)}`);
      }
    }
  }
}

/**
 * 运行演示流程
 */
async function runDemo(opts: DemoOptions): Promise<void> {
  return new Promise((resolve, reject) => {
    const spinner = ora({
      text: colors.gray('正在生成模拟数据并运行分析...'),
      spinner: 'dots',
    }).start();

    const args = ['-m', 'src.main_pipeline', '--demo', '--output', opts.output];

    if (opts.verbose) args.push('--verbose');

    const pythonProcess = spawn('python', args, {
      cwd: path.join(__dirname, '..', '..'),
      stdio: opts.verbose ? 'inherit' : 'pipe',
    });

    let output = '';
    let errorOutput = '';

    if (!opts.verbose) {
      pythonProcess.stdout?.on('data', (data) => {
        output += data.toString();
      });
      pythonProcess.stderr?.on('data', (data) => {
        errorOutput += data.toString();
      });
    }

    pythonProcess.on('close', (code) => {
      if (code === 0) {
        spinner.succeed(colors.green('演示完成！'));

        // 尝试解析 JSON 输出
        if (output && !opts.verbose) {
          try {
            const result = JSON.parse(output);
            displayAnalysisSummary(result);
          } catch {
            console.log(output);
          }
        }

        if (opts.output) {
          console.log(colors.blue(`\n报告输出目录: ${opts.output}`));
        }

        resolve();
      } else {
        spinner.fail(colors.red(`演示失败，退出码: ${code}`));
        if (errorOutput) console.error(colors.red(errorOutput));
        reject(new Error(`Demo process exited with code ${code}`));
      }
    });

    pythonProcess.on('error', (err) => {
      spinner.fail(colors.red('启动演示进程失败'));
      console.error(colors.red(err.message));
      reject(err);
    });
  });
}

/**
 * 运行标注工具
 */
async function runAnnotationTool(opts: AnnotateOptions): Promise<void> {
  return new Promise((resolve, reject) => {
    console.log(colors.blue('输入文件: ') + opts.input);
    console.log(colors.blue('输出文件: ') + opts.output);

    const args = ['-m', 'src.annotation_tool', '-i', opts.input, '-o', opts.output];

    if (opts.batchSize) {
      args.push('-b', opts.batchSize.toString());
    }

    const pythonProcess = spawn('python', args, {
      cwd: path.join(__dirname, '..', '..'),
      stdio: 'inherit',
    });

    pythonProcess.on('close', (code) => {
      if (code === 0) {
        resolve();
      } else {
        reject(new Error(`Annotation tool exited with code ${code}`));
      }
    });

    pythonProcess.on('error', (err) => {
      console.error(colors.red('启动标注工具失败: ') + err.message);
      reject(err);
    });
  });
}

// 解析命令行参数
program.parse(process.argv);

// 如果没有任何命令，显示帮助
if (process.argv.length === 2) {
  program.help();
}
