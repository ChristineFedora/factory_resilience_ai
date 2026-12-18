#!/usr/bin/env python
"""Benchmark different LLM providers on the incident platform.

Tests response quality, speed, cost, and reliability for each provider.
"""

import os
import json
import time
import sys
from pathlib import Path
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def test_provider(provider_name, scenario_path, runs=2):
    """Test a specific LLM provider."""
    from ipf import config, scen, live
    
    print(f"\n{'='*70}")
    print(f"Testing: {provider_name}")
    print(f"{'='*70}")
    
    cfg = config.load()
    results = {
        "provider": provider_name,
        "runs": [],
        "errors": 0,
        "total_time": 0,
        "success": False
    }
    
    for run_num in range(runs):
        print(f"\nRun {run_num + 1}/{runs}...", end=" ")
        sys.stdout.flush()
        
        try:
            start = time.time()
            eng = scen.run(scenario_path, cfg, ai=lambda ctx: live.live_model(ctx, provider=provider_name.lower()))
            elapsed = time.time() - start
            
            summary = eng.summary()
            
            results["runs"].append({
                "time_seconds": round(elapsed, 2),
                "incident": summary.get("incident"),
                "status": summary.get("status"),
                "hypotheses_count": len(summary.get("hypotheses", [])),
                "audit_rows": summary.get("audit_rows")
            })
            
            results["total_time"] += elapsed
            print(f"[OK] {elapsed:.2f}s")
            
        except Exception as e:
            results["errors"] += 1
            print(f"[ERROR] {str(e)[:60]}")
    
    if results["errors"] == 0:
        results["success"] = True
        results["avg_time"] = round(results["total_time"] / runs, 2)
    
    return results

def print_results_table(all_results):
    """Print results in a formatted table."""
    print(f"\n\n{'='*80}")
    print(f"{'BENCHMARK RESULTS':^80}")
    print(f"{'='*80}\n")
    
    print(f"{'Provider':<18} {'Status':<12} {'Time (s)':<12} {'Cost':<15} {'Notes':<20}")
    print(f"{'-'*80}")
    
    # Pricing info (approximate for free tier/cheapest option)
    pricing = {
        "openai": "GPT-3.5: $0.0005/1K in",
        "anthropic": "Claude 3 Haiku: $0.25/1M in",
        "google": "Gemini Flash: Free for now",
        "groq": "Free tier available",
        "local": "Free (local)",
        "lmstudio": "Free (local)",
        "azure": "Pay-as-you-go",
        "mock": "N/A (rule-based)"
    }
    
    for result in all_results:
        provider = result["provider"]
        status = "PASS" if result["success"] else "FAIL"
        time_str = f"{result.get('avg_time', 'N/A')}" if result["success"] else "ERROR"
        cost = pricing.get(provider.lower(), "Unknown")
        
        notes = ""
        if not result["success"]:
            notes = f"({result['errors']} failures)"
        elif result.get("avg_time", 0) < 2:
            notes = "FAST"
        elif result.get("avg_time", 0) > 10:
            notes = "SLOW"
        
        print(f"{provider:<18} {status:<12} {time_str:<12} {cost:<15} {notes:<20}")
    
    print(f"\n{'='*80}\n")

def print_comparison_analysis(all_results):
    """Analyze and print comparison."""
    print(f"{'='*80}")
    print(f"{'ANALYSIS & RECOMMENDATION':^80}")
    print(f"{'='*80}\n")
    
    successful = [r for r in all_results if r["success"]]
    
    if not successful:
        print("No providers succeeded. Check API keys in .env file.\n")
        return
    
    # Sort by speed
    by_speed = sorted(successful, key=lambda x: x.get("avg_time", float('inf')))
    fastest = by_speed[0]
    
    print(f"FASTEST: {fastest['provider']}")
    print(f"  Average time: {fastest['avg_time']}s")
    print(f"  Good for: Real-time incident response\n")
    
    # Find reliable (most consistent)
    if len(successful) > 1:
        print(f"RECOMMENDED (Based on Free Tier):")
        
        free_tier = {
            "google": "Gemini Flash - Unlimited free quota (some limits)",
            "groq": "Groq - Free tier with reasonable limits",
            "local": "Local LLM - Completely free, no rate limits",
            "openai": "GPT-3.5-Turbo - $5 free credit (3 months)",
            "anthropic": "Claude 3 Haiku - $5 free credit (3 months)"
        }
        
        for prov, desc in free_tier.items():
            if any(r["provider"].lower() == prov for r in successful):
                print(f"  • {desc}")
    
    print(f"\nDETAILED RESULTS:\n")
    for result in by_speed:
        print(f"{result['provider']}:")
        print(f"  Runs: {len(result['runs'])}/{result['runs'].__len__() if result['runs'] else 0}")
        if result['runs']:
            print(f"  Avg time: {result.get('avg_time')}s")
            print(f"  Results: {result['runs'][0].get('hypotheses_count', '?')} hypotheses per run")
        print()

def main():
    """Main benchmark routine."""
    print(f"\n{'='*80}")
    print(f"{'Incident Platform - LLM Provider Benchmark':^80}")
    print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S'):^80}")
    print(f"{'='*80}\n")
    
    # Check if .env exists
    env_path = Path(__file__).parent / ".env"
    if not env_path.exists():
        print(f"WARNING: .env file not found at {env_path}")
        print(f"Copy from .env.example and add your API keys.\n")
        print(f"Continuing with mock provider...\n")
        providers = ["mock"]
    else:
        print(f"Using .env file: {env_path}\n")
        providers = ["mock", "openai", "anthropic", "google", "groq", "local", "azure"]
    
    # Test scenario
    scenario = "scenarios/golden.json"
    
    print(f"Test scenario: {scenario}")
    print(f"Running 2 iterations per provider for consistency...\n")
    
    all_results = []
    
    for provider in providers:
        # Mock doesn't need API keys
        if provider == "mock":
            # Test mock separately
            print(f"\n{'='*70}")
            print(f"Testing: {provider} (rule-based fallback)")
            print(f"{'='*70}\n")
            
            try:
                from ipf import config, scen, mock
                
                cfg = config.load()
                start = time.time()
                eng = scen.run(scenario, cfg, ai=mock.mock)
                elapsed = time.time() - start
                
                summary = eng.summary()
                
                result = {
                    "provider": "mock",
                    "success": True,
                    "runs": [{
                        "time_seconds": round(elapsed, 2),
                        "incident": summary.get("incident"),
                        "status": summary.get("status"),
                        "hypotheses_count": len(summary.get("hypotheses", []))
                    }],
                    "total_time": elapsed,
                    "avg_time": round(elapsed, 2),
                    "errors": 0
                }
                
                all_results.append(result)
                print(f"[OK] {elapsed:.2f}s")
                
            except Exception as e:
                print(f"[ERROR] {e}")
            
            continue
        
        # For other providers, check if API key is set
        env_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "google": "GOOGLE_API_KEY",
            "groq": "GROQ_API_KEY",
            "local": "LOCAL_LLM_URL",
            "azure": "AZURE_OPENAI_KEY",
            "lmstudio": "LMSTUDIO_URL"
        }
        
        api_key_name = env_map.get(provider)
        if api_key_name and not os.getenv(api_key_name):
            print(f"\n{'='*70}")
            print(f"Skipping: {provider} (no {api_key_name} in .env)")
            print(f"{'='*70}")
            continue
        
        # Test the provider
        result = test_provider(provider, scenario, runs=2)
        all_results.append(result)
    
    # Print summary
    print_results_table(all_results)
    print_comparison_analysis(all_results)
    
    # Save results to file
    results_file = "benchmark_results.json"
    with open(results_file, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"Results saved to: {results_file}\n")

if __name__ == "__main__":
    main()
