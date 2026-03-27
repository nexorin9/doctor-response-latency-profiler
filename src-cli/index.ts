#!/usr/bin/env node

import { Command } from 'commander';
import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';
import ora, { Ora } from 'ora';

const program = new Command();

// Get project root directory (parent of src-cli)
const projectRoot = path.resolve(__dirname, '..');

interface AnalyzeOptions {
  doctorId?: string;
  deptId?: string;
  dateRange?: string[];
  output?: string;
  visualize?: boolean;
  reportType?: string;
  config?: string;
}

interface BatchOptions {
  output?: string;
  visualize?: boolean;
  config?: string;
}

/**
 * Call Python profiler script with arguments
 */
async function callPython(scriptName: string, args: string[], spinner?: Ora): Promise<string> {
  return new Promise((resolve, reject) => {
    // Use -m to run as module for proper imports
    const moduleName = scriptName.replace('.py', '');
    const proc = spawn('python', ['-m', `src.${moduleName}`, ...args], {
      cwd: projectRoot,
      shell: true
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (data) => {
      stdout += data.toString();
    });

    proc.stderr.on('data', (data) => {
      stderr += data.toString();
    });

    proc.on('close', (code) => {
      if (code === 0) {
        resolve(stdout);
      } else {
        // Provide more helpful error messages
        let errorMsg = stderr || `Python script exited with code ${code}`;
        if (stderr.includes('FileNotFoundError')) {
          errorMsg = `数据文件未找到，请确保 data/his_operations.csv 存在\n详情: ${stderr}`;
        } else if (stderr.includes('doctor')) {
          errorMsg = `医生ID不存在或数据中无该医生记录\n详情: ${stderr}`;
        } else if (stderr.includes('department')) {
          errorMsg = `科室ID不存在或数据中无该科室记录\n详情: ${stderr}`;
        }
        reject(new Error(errorMsg));
      }
    });

    proc.on('error', (err) => {
      reject(new Error(`无法启动Python进程，请确保已安装Python 3: ${err.message}`));
    });
  });
}

/**
 * Ensure reports directory exists
 */
function ensureReportsDir(): string {
  const reportsDir = path.join(projectRoot, 'reports');
  if (!fs.existsSync(reportsDir)) {
    fs.mkdirSync(reportsDir, { recursive: true });
  }
  return reportsDir;
}

// Main analyze command
program
  .name('dr-laten')
  .description('医生操作响应延迟画像系统 CLI')
  .version('1.0.0');

// Analyze single doctor
program
  .command('analyze')
  .description('分析单个医生')
  .requiredOption('--doctor-id <id>', '医生ID')
  .option('--date-range <values...>', '日期范围（格式：YYYY-MM-DD）')
  .option('--output <format>', '输出格式（json/csv/markdown）', 'json')
  .option('--output-dir <path>', '输出目录', 'reports')
  .option('--visualize', '生成可视化图表', false)
  .option('--report-type <type>', '报告类型（doctor/department/summary）', 'doctor')
  .option('--config <path>', '配置文件路径（YAML格式）')
  .action(async (options) => {
    const spinner = ora('正在初始化分析...').start();
    try {
      const args: string[] = ['--doctor-id', options.doctorId];

      if (options.dateRange) {
        args.push('--start-date', options.dateRange[0], '--end-date', options.dateRange[1]);
      }

      // Map CLI format to Python format
      const formatMap: Record<string, string> = {
        'json': 'json',
        'csv': 'txt',  // CSV uses txt as closest match
        'markdown': 'markdown'
      };
      args.push('--format', formatMap[options.output] || 'json');
      args.push('--output', options.outputDir);

      if (options.visualize) {
        args.push('--visualize');
      }

      args.push('--report-type', options.reportType || 'doctor');

      // Pass config file to Python if specified
      if (options.config) {
        args.push('--config', options.config);
      }

      spinner.text = `正在分析医生 ${options.doctorId}...`;
      const result = await callPython('main.py', args, spinner);
      spinner.succeed(`医生 ${options.doctorId} 分析完成`);
      console.log(result);
    } catch (error) {
      spinner.fail('分析失败');
      console.error('错误:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

// Analyze department
program
  .command('analyze-dept')
  .description('分析科室')
  .requiredOption('--dept-id <id>', '科室ID')
  .option('--date-range <values...>', '日期范围')
  .option('--output <format>', '输出格式', 'json')
  .option('--output-dir <path>', '输出目录', 'reports')
  .option('--visualize', '生成可视化图表', false)
  .option('--report-type <type>', '报告类型', 'department')
  .option('--config <path>', '配置文件路径（YAML格式）')
  .action(async (options) => {
    const spinner = ora('正在初始化科室分析...').start();
    try {
      const args: string[] = ['--dept-id', options.deptId];

      if (options.dateRange) {
        args.push('--start-date', options.dateRange[0], '--end-date', options.dateRange[1]);
      }

      const formatMap: Record<string, string> = {
        'json': 'json',
        'csv': 'txt',
        'markdown': 'markdown'
      };
      args.push('--format', formatMap[options.output] || 'json');
      args.push('--output', options.outputDir);

      if (options.visualize) {
        args.push('--visualize');
      }

      args.push('--report-type', options.reportType || 'department');

      // Pass config file to Python if specified
      if (options.config) {
        args.push('--config', options.config);
      }

      spinner.text = `正在分析科室 ${options.deptId}...`;
      const result = await callPython('main.py', args, spinner);
      spinner.succeed(`科室 ${options.deptId} 分析完成`);
      console.log(result);
    } catch (error) {
      spinner.fail('科室分析失败');
      console.error('错误:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

// Analyze all doctors
program
  .command('analyze-all')
  .description('全院分析')
  .option('--date-range <values...>', '日期范围')
  .option('--output <format>', '输出格式', 'json')
  .option('--output-dir <path>', '输出目录', 'reports')
  .option('--visualize', '生成可视化图表', false)
  .option('--report-type <type>', '报告类型', 'summary')
  .option('--config <path>', '配置文件路径（YAML格式）')
  .action(async (options) => {
    const spinner = ora('正在初始化全院分析...').start();
    try {
      const args: string[] = ['--all'];

      if (options.dateRange) {
        args.push('--start-date', options.dateRange[0], '--end-date', options.dateRange[1]);
      }

      const formatMap: Record<string, string> = {
        'json': 'json',
        'csv': 'txt',
        'markdown': 'markdown'
      };
      args.push('--format', formatMap[options.output] || 'json');
      args.push('--output', options.outputDir);

      if (options.visualize) {
        args.push('--visualize');
      }

      args.push('--report-type', options.reportType || 'summary');

      // Pass config file to Python if specified
      if (options.config) {
        args.push('--config', options.config);
      }

      spinner.text = '正在进行全院分析，请稍候...';
      const result = await callPython('main.py', args, spinner);
      spinner.succeed('全院分析完成');
      console.log(result);
    } catch (error) {
      spinner.fail('全院分析失败');
      console.error('错误:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

// Generate report
program
  .command('report')
  .description('生成报告')
  .requiredOption('--doctor-id <id>', '医生ID')
  .option('--output <format>', '输出格式（json/markdown）', 'markdown')
  .option('--output-dir <path>', '输出目录', 'reports')
  .option('--report-type <type>', '报告类型（doctor/department/summary）', 'doctor')
  .option('--config <path>', '配置文件路径（YAML格式）')
  .action(async (options) => {
    const spinner = ora('正在生成报告...').start();
    try {
      const reportsDir = options.outputDir || ensureReportsDir();
      const formatMap: Record<string, string> = {
        'json': 'json',
        'markdown': 'markdown'
      };

      const args: string[] = [
        '--doctor-id', options.doctorId,
        '--report-only',
        '--format', formatMap[options.output] || 'markdown',
        '--output', reportsDir,
        '--report-type', options.reportType || 'doctor'
      ];

      // Pass config file to Python if specified
      if (options.config) {
        args.push('--config', options.config);
      }

      spinner.text = `正在生成医生 ${options.doctorId} 的报告...`;
      const result = await callPython('main.py', args, spinner);
      spinner.succeed('报告生成完成');
      console.log(result);
    } catch (error) {
      spinner.fail('报告生成失败');
      console.error('错误:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

// Batch analyze
program
  .command('batch')
  .description('批量分析')
  .requiredOption('--file <path>', '医生ID列表文件')
  .option('--output <format>', '输出格式 (json/table/all)', 'table')
  .option('--output-dir <path>', '输出目录', 'reports')
  .option('--visualize', '生成可视化图表', false)
  .option('--config <path>', '配置文件路径（YAML格式）')
  .action(async (options) => {
    const spinner = ora('正在读取医生列表...').start();
    try {
      if (!fs.existsSync(options.file)) {
        spinner.fail('文件不存在');
        console.error(`错误: 文件不存在 ${options.file}`);
        process.exit(1);
      }

      // 验证文件格式正确（带 # 注释支持）
      const doctorIds = fs.readFileSync(options.file, 'utf-8')
        .split('\n')
        .map(line => line.trim())
        .filter(line => line.length > 0 && !line.startsWith('#'));

      if (doctorIds.length === 0) {
        spinner.fail('文件中没有有效的医生ID');
        process.exit(1);
      }

      spinner.succeed(`已加载 ${doctorIds.length} 名医生`);
      console.log(`\n开始批量分析（高效模式：单次 Python 调用）...\n`);

      // 调用 Python 批量分析（高效模式 - 一次调用）
      const batchSpinner = ora('正在执行批量分析...').start();
      let batchResult;

      try {
        // 构建参数列表
        const batchArgs: string[] = [
          '--batch',
          '--batch-file', options.file,
          '--format', 'json',
          '--output', options.outputDir || 'reports'
        ];

        // Pass config file to Python if specified
        if (options.config) {
          batchArgs.push('--config', options.config);
        }

        batchResult = await callPython('main.py', batchArgs, batchSpinner);

        // 解析返回的 JSON
        let jsonData;
        try {
          jsonData = JSON.parse(batchResult);
        } catch (parseError) {
          batchSpinner.fail('解析批量结果失败');
          console.error('错误: Python 返回的不是有效 JSON');
          console.error('原始输出:', batchResult);
          process.exit(1);
        }

        batchSpinner.succeed('批量分析完成');
        console.log(`\n${'='.repeat(60)}`);
        console.log(`批量分析完成: ${jsonData.total_doctors} 名医生`);
        console.log('='.repeat(60));

        const reportsDir = options.outputDir || ensureReportsDir();
        const outputFormat = options.output || 'table';

        // 构建汇总数据
        const summaryData: any[] = [];
        const latencyByDoctor = jsonData.latency?.by_doctor || {};
        const anomalyByDoctor = jsonData.anomaly?.by_doctor || {};

        for (const doctorId of doctorIds) {
          const latency = latencyByDoctor[doctorId];
          const anomaly = anomalyByDoctor[doctorId];

          if (latency && anomaly) {
            summaryData.push({
              doctor_id: doctorId,
              total_ops: latency.total_operations || 0,
              mean_latency: latency.overall?.mean || 0,
              anomaly_score: anomaly.anomaly_score || 0,
              anomaly_type: anomaly.anomaly_type || 'unknown'
            });
          } else {
            // 医生数据不存在
            summaryData.push({
              doctor_id: doctorId,
              total_ops: 0,
              mean_latency: 0,
              anomaly_score: -1,
              anomaly_type: 'not_found'
            });
          }
        }

        if (outputFormat === 'table' || outputFormat === 'all') {
          // 使用 cli-table3 显示汇总表格
          const Table = require('cli-table3');

          const table = new Table({
            head: ['医生ID', '操作数', '平均时延(min)', '异常评分', '异常类型'],
            colWidths: [15, 12, 18, 14, 15],
            style: {
              head: ['cyan'],
              border: ['grey'],
            }
          });

          for (const row of summaryData) {
            table.push([
              row.doctor_id,
              row.total_ops.toString(),
              row.mean_latency > 0 ? row.mean_latency.toFixed(2) : 'N/A',
              row.anomaly_score >= 0 ? row.anomaly_score.toFixed(1) : 'N/A',
              row.anomaly_type
            ]);
          }

          console.log('\n📊 批量分析汇总表:\n');
          console.log(table.toString());
        }

        if (outputFormat === 'json' || outputFormat === 'all') {
          // 输出结构化 JSON 供系统集成
          const structuredOutput = {
            batch_id: `batch_${Date.now()}`,
            timestamp: new Date().toISOString(),
            python_batch_id: jsonData.batch_id,
            summary: {
              total: doctorIds.length,
              high_risk: jsonData.anomaly?.summary?.high_risk_count || 0,
              avg_anomaly_score: jsonData.anomaly?.summary?.avg_anomaly_score || 0
            },
            doctors: summaryData,
            full_results: jsonData
          };

          const jsonOutputFile = path.join(reportsDir, `batch_results_${Date.now()}.json`);
          fs.writeFileSync(jsonOutputFile, JSON.stringify(structuredOutput, null, 2), 'utf-8');
          console.log(`\n📄 JSON结果已保存至: ${jsonOutputFile}`);
        }

        // 如果只需要表格输出，也保存一份CSV格式
        if (outputFormat === 'table') {
          const csvLines = ['doctor_id,total_operations,mean_latency,anomaly_score,anomaly_type'];
          for (const row of summaryData) {
            csvLines.push(`${row.doctor_id},${row.total_ops},${row.mean_latency},${row.anomaly_score},${row.anomaly_type}`);
          }
          const csvOutputFile = path.join(reportsDir, `batch_summary_${Date.now()}.csv`);
          fs.writeFileSync(csvOutputFile, csvLines.join('\n'), 'utf-8');
          console.log(`📊 CSV汇总已保存至: ${csvOutputFile}`);
        }

        console.log('='.repeat(60));

      } catch (error) {
        batchSpinner.fail('批量分析失败');
        console.error('错误:', error instanceof Error ? error.message : error);
        process.exit(1);
      }

    } catch (error) {
      spinner.fail('批量分析失败');
      console.error('错误:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

// Interactive mode
program
  .command('interactive')
  .alias('i')
  .description('交互式模式')
  .action(async () => {
    const spinner = ora('正在初始化交互模式...').start();
    try {
      const inquirer = await import('inquirer');
      spinner.succeed('交互模式已启动');

      // Helper function for paginated display
      async function paginatedBrowse<T>(
        items: T[],
        pageSize: number,
        displayFn: (item: T, index: number) => string,
        itemName: string = '项'
      ): Promise<{ selected: T; index: number } | null> {
        let startIndex = 0;
        let currentPage = 0;
        const totalPages = Math.ceil(items.length / pageSize);

        while (startIndex < items.length) {
          const pageItems = items.slice(startIndex, startIndex + pageSize);
          const choices = pageItems.map((item, idx) => ({
            name: displayFn(item, startIndex + idx),
            value: startIndex + idx
          }));

          // Add navigation choices
          const navChoices: any[] = [];
          if (currentPage > 0) {
            navChoices.push({ name: '◀ 上一页', value: 'prev' });
          }
          if (startIndex + pageSize < items.length) {
            navChoices.push({ name: '▶ 下一页', value: 'next' });
          }
          if (startIndex > 0 || startIndex + pageSize < items.length) {
            navChoices.push({ name: '🔙 返回主菜单', value: 'back' });
          }

          choices.push(...navChoices);

          const { action } = await inquirer.default.prompt([
            {
              type: 'list',
              name: 'action',
              message: `显示 ${startIndex + 1}-${Math.min(startIndex + pageSize, items.length)} / ${items.length} ${itemName}，请选择:`,
              choices: choices
            }
          ]);

          if (action === 'prev') {
            startIndex = Math.max(0, startIndex - pageSize);
            currentPage--;
          } else if (action === 'next') {
            startIndex += pageSize;
            currentPage++;
          } else if (action === 'back') {
            return null;
          } else {
            return { selected: items[action as number], index: action as number };
          }
        }
        return null;
      }

      // Helper to get doctor info for display
      function displayDoctorItem(doctor: { doctor_id: string; department: string; name?: string }, index: number): string {
        return `${index + 1}. ${doctor.doctor_id} - ${doctor.department}${doctor.name ? ` (${doctor.name})` : ''}`;
      }

      // Load doctor list from Python
      async function loadDoctorList(): Promise<{ doctor_id: string; department: string; name?: string }[]> {
        return new Promise((resolve, reject) => {
          const proc = spawn('python', ['-m', 'src.data_loader', '--list-doctors'], {
            cwd: projectRoot,
            shell: true
          });

          let stdout = '';
          let stderr = '';

          proc.stdout.on('data', (data) => { stdout += data.toString(); });
          proc.stderr.on('data', (data) => { stderr += data.toString(); });

          proc.on('close', (code) => {
            if (code === 0) {
              try {
                const doctors = JSON.parse(stdout);
                resolve(doctors);
              } catch {
                // Fallback: try to get basic list
                resolve([]);
              }
            } else {
              // If data file doesn't exist or other error, return empty
              resolve([]);
            }
          });

          proc.on('error', () => resolve([]));
        });
      }

      // Run analysis and return result
      async function runAnalysisAndGetResult(
        mode: 'doctor' | 'dept' | 'all',
        id: string
      ): Promise<any> {
        const args: string[] = mode === 'all'
          ? ['--all', '--format', 'json']
          : mode === 'dept'
            ? ['--dept-id', id, '--format', 'json']
            : ['--doctor-id', id, '--format', 'json'];

        args.push('--output', 'reports');

        const result = await callPython('main.py', args);
        try {
          return JSON.parse(result);
        } catch {
          return { raw: result };
        }
      }

      // Main interactive loop
      let shouldContinue = true;
      while (shouldContinue) {
        const { mode } = await inquirer.default.prompt([
          {
            type: 'list',
            name: 'mode',
            message: '请选择操作',
            choices: [
              { name: '🔍 单医生分析', value: 'analyze' },
              { name: '🏥 科室分析', value: 'analyze-dept' },
              { name: '📊 全院分析', value: 'analyze-all' },
              { name: '📋 查看历史报告', value: 'view-reports' },
              { name: '❓ 帮助', value: 'help' },
              { name: '🚪 退出', value: 'exit' }
            ]
          }
        ]);

        if (mode === 'exit') {
          console.log('再见！');
          process.exit(0);
        }

        if (mode === 'help') {
          console.log('\n📖 使用帮助:');
          console.log('- 单医生分析: 输入医生ID，分析该医生的操作时延');
          console.log('- 科室分析: 从列表选择科室，分析该科室所有医生');
          console.log('- 全院分析: 分析所有医生的时延情况');
          console.log('- 查看历史报告: 浏览之前生成的报告文件\n');
          continue;
        }

        if (mode === 'view-reports') {
          // Browse reports directory
          const reportsDir = path.join(projectRoot, 'reports');
          if (!fs.existsSync(reportsDir)) {
            console.log('暂无历史报告。');
            continue;
          }

          const reportFiles = fs.readdirSync(reportsDir)
            .filter(f => f.endsWith('.json') || f.endsWith('.md'))
            .map(f => ({
              name: f,
              path: path.join(reportsDir, f),
              time: fs.statSync(path.join(reportsDir, f)).mtime
            }))
            .sort((a, b) => b.time.getTime() - a.time.getTime());

          if (reportFiles.length === 0) {
            console.log('暂无历史报告。');
            continue;
          }

          const PAGE_SIZE = 10;
          const result = await paginatedBrowse(
            reportFiles,
            PAGE_SIZE,
            (f) => `${f.name} (${f.time.toLocaleString('zh-CN')})`,
            '报告文件'
          );

          if (result) {
            const content = fs.readFileSync(result.selected.path, 'utf-8');
            console.log(`\n=== ${result.selected.name} ===`);
            console.log(content.substring(0, 2000));
            if (content.length > 2000) {
              console.log('\n... (内容过长，已截断)');
            }
          }
          continue;
        }

        if (mode === 'analyze-all') {
          const { confirm } = await inquirer.default.prompt([
            {
              type: 'confirm',
              name: 'confirm',
              message: '确定要进行全院分析吗？这可能需要较长时间。'
            }
          ]);
          if (!confirm) continue;

          const allSpinner = ora('正在进行全院分析...').start();
          try {
            const result = await runAnalysisAndGetResult('all', '');
            allSpinner.succeed('全院分析完成');

            // Display summary
            console.log('\n📊 分析结果摘要:');
            if (result.anomaly?.summary) {
              const summary = result.anomaly.summary;
              console.log(`- 总医生数: ${summary.total_doctors || result.total_doctors || 'N/A'}`);
              console.log(`- 高风险医生: ${summary.high_risk_count || 0}`);
              console.log(`- 平均异常评分: ${(summary.avg_anomaly_score || 0).toFixed(1)}`);
            }

            // Offer to export
            const { wantExport } = await inquirer.default.prompt([
              {
                type: 'confirm',
                name: 'wantExport',
                message: '是否导出详细报告？'
              }
            ]);

            if (wantExport) {
              await callPython('main.py', ['--all', '--format', 'markdown', '--output', 'reports']);
              console.log('报告已保存至 reports/ 目录');
            }
          } catch (error) {
            allSpinner.fail('全院分析失败');
            console.error('错误:', error instanceof Error ? error.message : error);
          }
          continue;
        }

        if (mode === 'analyze-dept') {
          // Get list of departments from data
          const { deptId } = await inquirer.default.prompt([
            {
              type: 'input',
              name: 'deptId',
              message: '请输入科室ID (如 DEPT01):',
              validate: (val) => val.length > 0 || '科室ID不能为空'
            }
          ]);

          const deptSpinner = ora(`正在分析科室 ${deptId}...`).start();
          try {
            const result = await runAnalysisAndGetResult('dept', deptId);
            deptSpinner.succeed(`科室 ${deptId} 分析完成`);

            // Display department summary
            console.log('\n🏥 科室分析结果:');
            if (result.department) {
              const dept = result.department;
              console.log(`- 科室ID: ${deptId}`);
              console.log(`- 医生总数: ${dept.doctor_count || 'N/A'}`);
              console.log(`- 平均时延: ${(dept.avg_latency || 0).toFixed(1)} 分钟`);
              console.log(`- 高风险医生数: ${dept.high_risk_count || 0}`);
            }

            // Offer to export
            const { wantExport } = await inquirer.default.prompt([
              {
                type: 'confirm',
                name: 'wantExport',
                message: '是否导出科室报告？'
              }
            ]);

            if (wantExport) {
              await callPython('main.py', ['--dept-id', deptId, '--format', 'markdown', '--output', 'reports']);
              console.log('报告已保存至 reports/ 目录');
            }
          } catch (error) {
            deptSpinner.fail('科室分析失败');
            console.error('错误:', error instanceof Error ? error.message : error);
          }
          continue;
        }

        if (mode === 'analyze') {
          // First try to get doctor list for selection
          const doctorSpinner = ora('正在加载医生列表...').start();
          let doctorList: { doctor_id: string; department: string; name?: string }[] = [];

          try {
            // Call Python to get doctor list with department info
            const proc = spawn('python', [
              '-c',
              `import sys; sys.path.insert(0, '.'); from src.data_loader import load_doctor_info; df = load_doctor_info('data/doctor_info.csv'); print(df.to_json(orient='records', force_ascii=False))`
            ], {
              cwd: projectRoot,
              shell: true
            });

            let stdout = '';
            let stderr = '';
            proc.stdout.on('data', (data) => { stdout += data.toString(); });
            proc.stderr.on('data', (data) => { stderr += data.toString(); });

            await new Promise<void>((resolve) => {
              proc.on('close', () => resolve());
            });

            if (stdout.trim()) {
              doctorList = JSON.parse(stdout);
            }
          } catch {
            // Fallback to empty list
          }
          doctorSpinner.succeed('医生列表已加载');

          let selectedDoctorId: string | null = null;

          if (doctorList.length > 0) {
            // Show paginated doctor list
            const PAGE_SIZE = 10;
            const result = await paginatedBrowse(
              doctorList,
              PAGE_SIZE,
              displayDoctorItem,
              '医生'
            );

            if (result === null) {
              // User chose to go back
              continue;
            }
            selectedDoctorId = result.selected.doctor_id;
          } else {
            // No list available, ask for ID directly
            const { doctorId } = await inquirer.default.prompt([
              {
                type: 'input',
                name: 'doctorId',
                message: '请输入医生ID (如 D001):',
                validate: (val) => val.length > 0 || '医生ID不能为空'
              }
            ]);
            selectedDoctorId = doctorId;
          }

          // Run analysis for selected doctor
          const analysisSpinner = ora(`正在分析医生 ${selectedDoctorId}...`).start();
          try {
            const result = await runAnalysisAndGetResult('doctor', selectedDoctorId!);
            analysisSpinner.succeed(`医生 ${selectedDoctorId} 分析完成`);

            // Display result summary
            console.log('\n👨‍⚕️ 医生分析结果:');
            console.log(`- 医生ID: ${selectedDoctorId}`);
            if (result.latency) {
              const lat = result.latency;
              console.log(`- 平均时延: ${(lat.overall?.mean || 0).toFixed(1)} 分钟`);
              console.log(`- 中位数时延: ${(lat.overall?.median || 0).toFixed(1)} 分钟`);
            }
            if (result.anomaly) {
              console.log(`- 异常评分: ${(result.anomaly.anomaly_score || 0).toFixed(1)}`);
              console.log(`- 异常类型: ${result.anomaly.anomaly_type || 'N/A'}`);
            }
            if (result.cluster) {
              console.log(`- 工作模式: ${result.cluster.cluster_label || 'N/A'}`);
            }

            // Show detailed stats
            if (result.latency?.details) {
              const details = result.latency.details;
              console.log('\n📈 各操作类型时延:');
              for (const [opType, stats] of Object.entries(details)) {
                const s = stats as any;
                console.log(`  - ${opType}: 均值=${s.mean?.toFixed(1) || 'N/A'}min, 异常率=${((s.anomaly_rate || 0) * 100).toFixed(1)}%`);
              }
            }

            // Offer to generate full report
            const { wantReport } = await inquirer.default.prompt([
              {
                type: 'confirm',
                name: 'wantReport',
                message: '是否生成详细报告？'
              }
            ]);

            if (wantReport) {
              const reportSpinner = ora('正在生成报告...').start();
              try {
                await callPython('main.py', [
                  '--doctor-id', selectedDoctorId!,
                  '--report-only',
                  '--format', 'markdown',
                  '--output', 'reports'
                ]);
                reportSpinner.succeed('报告已生成');
                console.log('报告已保存至 reports/ 目录');
              } catch (error) {
                reportSpinner.fail('报告生成失败');
                console.error('错误:', error instanceof Error ? error.message : error);
              }
            }

            // Ask if user wants to continue
            const { continueAction } = await inquirer.default.prompt([
              {
                type: 'list',
                name: 'continueAction',
                message: '请选择:',
                choices: [
                  { name: '🔍 继续分析其他医生', value: 'continue' },
                  { name: '🔙 返回主菜单', value: 'menu' },
                  { name: '🚪 退出', value: 'exit' }
                ]
              }
            ]);

            if (continueAction === 'exit') {
              console.log('再见！');
              process.exit(0);
            } else if (continueAction === 'menu') {
              continue;
            }
            // else continue loop
          } catch (error) {
            analysisSpinner.fail('医生分析失败');
            console.error('错误:', error instanceof Error ? error.message : error);
          }
        }
      }
    } catch (error) {
      console.error('交互模式错误:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

program.parse(process.argv);

// If no command provided, show help
if (process.argv.length === 2) {
  program.help();
}
