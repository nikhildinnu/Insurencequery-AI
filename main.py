import os
import sys
from dotenv import load_dotenv
from agents.orchestrator_agent import create_orchestrator_agent

load_dotenv()

def print_section(title: str, char: str = "="):
    print(f"\n{char*80}")
    print(f"{title.center(80)}")
    print(f"{char*80}\n")

def print_result(result: dict):
    """Pretty print orchestrator result."""
    print("\n" + "-"*80)
    print("📊 ORCHESTRATOR RESULT")
    print("-"*80)
    
    print(f"\n✅ Success: {result.get('success')}")
    
    if result.get('success'):
        print(f"\n🔍 Extracted IDs:")
        for key, value in result.get('extracted_ids', {}).items():
            if value is not None:
                print(f"   • {key}: {value}")
        
        if result.get('db_results'):
            print(f"\n📋 Database Results:")
            if isinstance(result['db_results'], dict):
                for key, value in result['db_results'].items():
                    if key != 'raw_response':
                        print(f"   • {key}: {value}")
        
        if result.get('s3_results'):
            print(f"\n📄 S3 Documents:")
            if isinstance(result['s3_results'], dict):
                for key, value in result['s3_results'].items():
                    if key != 'raw_response':
                        print(f"   • {key}: {value}")
        
        print(f"\n💬 Final Response:")
        print("-"*80)
        print(result.get('final_response'))
        print("-"*80)
    
    else:
        print(f"\n❌ Error: {result.get('error')}")
    
    print("\n" + "-"*80)

def validate_env():
    """Validate required environment variables."""
    required_vars = [
        'DB_HOST',
        'DB_USER',
        'DB_PASSWORD',
        'DB_NAME',
        'OPENAI_API_KEY',
    ]
    
    optional_vars = [
        'AWS_ACCESS_KEY_ID',
        'AWS_SECRET_ACCESS_KEY',
        'AWS_REGION',
        'S3_BUCKET_NAME',
    ]
    
    print("\n🔐 Checking environment variables...")
    
    missing_required = []
    for var in required_vars:
        if not os.getenv(var):
            missing_required.append(var)
        else:
            print(f"   ✅ {var}")
    
    if missing_required:
        print(f"\n❌ Missing required environment variables: {', '.join(missing_required)}")
        print("\nPlease add these to your .env file:")
        for var in missing_required:
            print(f"   {var}=your_value")
        return False
    
    missing_optional = []
    for var in optional_vars:
        if not os.getenv(var):
            missing_optional.append(var)
    
    if missing_optional:
        print(f"\n⚠️  Optional variables not set: {', '.join(missing_optional)}")
        print("   S3 document fetching will be limited")
    
    print("\n✅ Environment validation complete\n")
    return True

def interactive_mode():
    """Run orchestrator in interactive mode (simple CLI)."""
    print_section("INTERACTIVE MODE - Ask Questions About Insurance Policies")
    orchestrator = create_orchestrator_agent()
    
    print("Commands:")
    print("  • Type a question about policies, claims, or documents")
    print("  • Type 'help' to see example queries")
    print("  • Type 'quit' or 'exit' to stop")
    print("  • Type 'clear' to clear the screen")
    
    session_count = 0
    while True:
        try:
            user_input = input("\n🔍 Your query: ").strip()
            
            if user_input.lower() in ('quit', 'exit'):
                print("\n👋 Thank you for using Insurance Policy Assistant!")
                print(f"   Processed {session_count} queries in this session")
                break
            
            if user_input.lower() == 'clear':
                os.system('clear' if os.name == 'posix' else 'cls')
                continue
            
            if user_input.lower() == 'help':
                print_section("Example Queries")
                examples = [
                    "Get me details for claim CLM-2024-00001",
                    "Show me policy POL-AUTO-10001 and its documents",
                    "Get customer CUST-123 information and their policies",
                ]
                for ex in examples:
                    print(f"  • {ex}")
                continue
            
            if not user_input:
                print("⚠️  Please enter a query")
                continue
            
            print(f"\n⏳ Processing your query...")
            result = orchestrator.process_query(user_input)
            print_result(result)
            session_count += 1
        
        except KeyboardInterrupt:
            print("\n\n⚠️  Session interrupted by user")
            print(f"   Processed {session_count} queries in this session")
            break
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
            print("   Please try again with a different query")

def print_help():
    help_text = """
Insurance Policy Assistant - Orchestrator

USAGE:
    python main.py [OPTIONS]

OPTIONS:
    --interactive   Interactive mode - ask custom questions
    --validate      Check environment configuration
    --help          Show this help message
"""
    print(help_text)

def main():
    print("\n" + "="*80)
    print("🏢 INSURANCE POLICY ASSISTANT - Multi-Agent Orchestrator".center(80))
    print("="*80)
    
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        if arg == '--help':
            print_help()
        elif arg == '--validate':
            validate_env()
        elif arg == '--interactive':
            if validate_env():
                interactive_mode()
        else:
            print(f"❌ Unknown option: {arg}")
            print("Use --help for available options")
    else:
        # Default: just validate env and show help
        if validate_env():
            print("\nRun with --interactive to start a CLI session, or use the Streamlit app (app.py) for a web UI.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
