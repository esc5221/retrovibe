#!/usr/bin/env python3
"""
AI 세션 분석 시스템 - 통합 CLI 인터페이스
"""

import click
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
import sys
import os

@click.group()
@click.pass_context
def cli(ctx):
    """AI 세션 수집 및 분석 도구"""
    ctx.ensure_object(dict)
    ctx.obj['data_dir'] = Path('./data')
    ctx.obj['prompts_dir'] = Path('./prompts')

@cli.command()
@click.option('--date', default=datetime.now().strftime('%Y-%m-%d'),
              help='수집할 날짜 (YYYY-MM-DD)')
@click.pass_context
def collect(ctx, date):
    """AI 세션 수집"""
    click.echo(f"🔄 {date} 세션 수집 중...")

    try:
        result = subprocess.run([
            sys.executable, 'collect.py',
            '--date', date,
            '--output', str(ctx.obj['data_dir'])
        ], capture_output=True, text=True, check=True)

        click.echo(result.stdout)
        click.echo(f"✅ 수집 완료: {date}")

    except subprocess.CalledProcessError as e:
        click.echo(f"❌ 수집 실패: {e.stderr}", err=True)
        sys.exit(1)

@cli.command()
@click.option('--date', help='분석할 날짜 (YYYY-MM-DD)')
@click.option('--from-date', help='시작 날짜 (YYYY-MM-DD)')
@click.option('--to-date', help='종료 날짜 (YYYY-MM-DD)')
@click.option('--days', type=int, help='최근 N일')
@click.option('--llm', default='gemini',
              type=click.Choice(['gemini', 'claude', 'gpt4', 'gpt3']),
              help='사용할 LLM')
@click.option('--template', default='daily_report',
              help='분석 템플릿')
@click.pass_context
def analyze(ctx, date, from_date, to_date, days, llm, template):
    """날짜/범위 분석"""

    # 날짜 범위 결정
    if from_date and to_date:
        click.echo(f"🧠 {from_date} ~ {to_date} 범위 분석 중... (LLM: {llm})")
        mode = 'range'
        date_arg = f"{from_date}:{to_date}"
    elif days:
        click.echo(f"🧠 최근 {days}일 분석 중... (LLM: {llm})")
        mode = 'days'
        date_arg = str(days)
    elif date:
        click.echo(f"🧠 {date} 분석 중... (LLM: {llm})")
        mode = 'single'
        date_arg = date
    else:
        # 기본값: 오늘
        date_arg = datetime.now().strftime('%Y-%m-%d')
        mode = 'single'
        click.echo(f"🧠 {date_arg} 분석 중... (LLM: {llm})")

    try:
        cmd = [
            sys.executable, 'analyze.py',
            mode,
            '--date', date_arg,
            '--llm', llm,
            '--template', template,
            '--data-dir', str(ctx.obj['data_dir']),
            '--prompts-dir', str(ctx.obj['prompts_dir'])
        ]

        result = subprocess.run(cmd, capture_output=False, text=True, check=True)
        # stdout은 이미 터미널에 출력됨

    except subprocess.CalledProcessError as e:
        click.echo(f"❌ 분석 실패: {e.stderr}", err=True)
        sys.exit(1)

@cli.command()
@click.argument('query')
@click.option('--llm', default='gemini',
              type=click.Choice(['gemini', 'claude', 'gpt4', 'gpt3']),
              help='사용할 LLM')
@click.option('--days', default=7, type=int,
              help='분석할 일수')
@click.pass_context
def ask(ctx, query, llm, days):
    """커스텀 질문"""
    click.echo(f"💭 질문 분석 중... (최근 {days}일, LLM: {llm})")

    try:
        result = subprocess.run([
            sys.executable, 'analyze.py',
            'custom',
            '--query', query,
            '--llm', llm,
            '--days', str(days),
            '--data-dir', str(ctx.obj['data_dir']),
            '--prompts-dir', str(ctx.obj['prompts_dir'])
        ], capture_output=True, text=True, check=True)

        click.echo(result.stdout)

    except subprocess.CalledProcessError as e:
        click.echo(f"❌ 분석 실패: {e.stderr}", err=True)
        sys.exit(1)

@cli.command()
@click.option('--llm', default='gemini',
              type=click.Choice(['gemini', 'claude', 'gpt4', 'gpt3']),
              help='사용할 LLM')
@click.option('--days', default=7, type=int,
              help='분석할 일수')
@click.pass_context
def trends(ctx, llm, days):
    """트렌드 분석"""
    click.echo(f"📈 트렌드 분석 중... (최근 {days}일, LLM: {llm})")

    try:
        result = subprocess.run([
            sys.executable, 'analyze.py',
            'trends',
            '--llm', llm,
            '--days', str(days),
            '--data-dir', str(ctx.obj['data_dir']),
            '--prompts-dir', str(ctx.obj['prompts_dir'])
        ], capture_output=True, text=True, check=True)

        click.echo(result.stdout)

    except subprocess.CalledProcessError as e:
        click.echo(f"❌ 분석 실패: {e.stderr}", err=True)
        sys.exit(1)

@cli.command()
@click.option('--date', default=datetime.now().strftime('%Y-%m-%d'),
              help='볼 날짜')
@click.option('--project', help='특정 프로젝트만')
@click.pass_context
def view(ctx, date, project):
    """세션 보기"""
    if project:
        file_path = ctx.obj['data_dir'] / 'by-project' / date / f'{project}.txt'
    else:
        file_path = ctx.obj['data_dir'] / 'daily' / f'{date}.txt'

    if not file_path.exists():
        click.echo(f"❌ 파일이 없습니다: {file_path}", err=True)
        sys.exit(1)

    # less로 파일 보기
    try:
        subprocess.run(['less', str(file_path)], check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        # less가 없으면 cat으로 대체
        try:
            subprocess.run(['cat', str(file_path)], check=True)
        except subprocess.CalledProcessError:
            click.echo(f"❌ 파일을 열 수 없습니다: {file_path}", err=True)

@cli.command()
@click.option('--keyword', help='검색 키워드')
@click.option('--days', default=7, type=int, help='검색할 일수')
@click.pass_context
def search(ctx, keyword, days):
    """세션 검색"""
    if not keyword:
        keyword = click.prompt('검색 키워드')

    click.echo(f"🔍 '{keyword}' 검색 중... (최근 {days}일)")

    found_files = []
    for i in range(days):
        date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        file_path = ctx.obj['data_dir'] / 'daily' / f'{date}.txt'

        if file_path.exists():
            try:
                content = file_path.read_text(encoding='utf-8')
                if keyword.lower() in content.lower():
                    found_files.append((date, file_path))
            except Exception:
                continue

    if not found_files:
        click.echo(f"❌ '{keyword}'를 찾을 수 없습니다.")
        return

    click.echo(f"✅ {len(found_files)}개 파일에서 발견:")
    for date, file_path in found_files:
        click.echo(f"  📅 {date}: {file_path}")

    # 첫 번째 파일의 관련 라인들 보여주기
    if found_files:
        first_file = found_files[0][1]
        click.echo(f"\n--- {found_files[0][0]} 관련 내용 ---")

        try:
            lines = first_file.read_text(encoding='utf-8').split('\n')
            for i, line in enumerate(lines):
                if keyword.lower() in line.lower():
                    # 앞뒤 2줄씩 컨텍스트와 함께 출력
                    start = max(0, i-2)
                    end = min(len(lines), i+3)
                    for j in range(start, end):
                        prefix = ">>> " if j == i else "    "
                        click.echo(f"{prefix}{lines[j]}")
                    click.echo("...")
                    break
        except Exception:
            pass

@cli.command()
@click.pass_context
def status(ctx):
    """현재 상태 확인"""
    click.echo("📊 AI 세션 분석 시스템 상태")
    click.echo("=" * 40)

    # 데이터 디렉토리 확인
    data_dir = ctx.obj['data_dir']
    if data_dir.exists():
        click.echo(f"✅ 데이터 디렉토리: {data_dir}")

        # 수집된 파일 수 확인
        daily_dir = data_dir / 'daily'
        if daily_dir.exists():
            txt_files = list(daily_dir.glob('*.txt'))
            meta_files = list(daily_dir.glob('*.meta'))
            click.echo(f"📁 일일 데이터: {len(txt_files)}개 파일")
            click.echo(f"📋 메타데이터: {len(meta_files)}개 파일")

            # 최근 파일들
            if txt_files:
                recent_files = sorted(txt_files, key=lambda x: x.name, reverse=True)[:3]
                click.echo("📅 최근 파일:")
                for f in recent_files:
                    size = f.stat().st_size
                    click.echo(f"  - {f.name} ({size:,} bytes)")

        # 분석 결과 확인
        analysis_dir = data_dir / 'analysis'
        if analysis_dir.exists():
            analysis_files = list(analysis_dir.glob('*.md'))
            click.echo(f"🧠 분석 결과: {len(analysis_files)}개 파일")
    else:
        click.echo(f"❌ 데이터 디렉토리가 없습니다: {data_dir}")

    # 프롬프트 디렉토리 확인
    prompts_dir = ctx.obj['prompts_dir']
    if prompts_dir.exists():
        daily_prompts = list((prompts_dir / 'daily').glob('*.txt'))
        custom_prompts = list((prompts_dir / 'custom').glob('*.txt'))
        click.echo(f"📝 프롬프트 템플릿: {len(daily_prompts + custom_prompts)}개")
    else:
        click.echo(f"❌ 프롬프트 디렉토리가 없습니다: {prompts_dir}")

@cli.command()
@click.option('--date', default=datetime.now().strftime('%Y-%m-%d'),
              help='자동 처리할 날짜')
@click.option('--llm', default='gemini',
              type=click.Choice(['gemini', 'claude', 'gpt4', 'gpt3']),
              help='사용할 LLM')
@click.pass_context
def auto(ctx, date, llm):
    """자동 수집 및 분석"""
    click.echo(f"🤖 {date} 자동 처리 시작...")

    # 1. 수집
    ctx.invoke(collect, date=date)

    # 2. 분석
    ctx.invoke(analyze, date=date, llm=llm)

    click.echo("✅ 자동 처리 완료!")

if __name__ == '__main__':
    cli()