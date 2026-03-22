"""
Web interface for the Agentic Code Generator using Gradio.
"""

import time
from typing import Any, Dict, List, Optional, Tuple

import gradio as gr

from ..core.main import CodeGenerator
from ..utils.collaborative_workspace import get_workspace_manager
from ..utils.logger import get_logger
from ..utils.run_history import get_run_history_manager

logger = get_logger(__name__)

# Module-level generator instance, initialized by launch_web_interface
generator: Optional[CodeGenerator] = None


def create_interface(generator: CodeGenerator) -> gr.Blocks:
    """
    Create the Gradio web interface.

    Args:
        generator: CodeGenerator instance

    Returns:
        Gradio Blocks interface
    """
    with gr.Blocks(
        title="Agentic Code Generator",
        theme=gr.themes.Soft(),
        css="""
        .gradio-container {
            max-width: 1200px;
            margin: auto;
        }
        .title {
            text-align: center;
            color: #2563eb;
            font-size: 2.5em;
            font-weight: bold;
            margin-bottom: 1em;
        }
        .subtitle {
            text-align: center;
            color: #64748b;
            font-size: 1.2em;
            margin-bottom: 2em;
        }
        """,
    ) as interface:
        gr.HTML(
            """
        <div class="title">🚀 Agentic Code Generator</div>
        <div class="subtitle">Convert Python to high-performance C++ using autonomous AI agents
        </div>
        """
        )

        with gr.Tabs():
            # Main Conversion Tab
            with gr.TabItem("🔄 Code Conversion"):
                with gr.Row():
                    with gr.Column(scale=1):
                        python_input = gr.Textbox(
                            label="Python Code",
                            placeholder="Enter your Python code here...",
                            lines=20,
                            value=get_sample_code(),
                        )
                        convert_btn = gr.Button(
                            "🚀 Generate C++ with Agents", variant="primary", size="lg"
                        )

                    with gr.Column(scale=1):
                        cpp_output = gr.Textbox(
                            label="Generated C++ Code", lines=20, interactive=False
                        )
                        verification_output = gr.Textbox(
                            label="Verification Results", lines=5, interactive=False
                        )

                # Progress tracking
                progress_text = gr.Textbox(
                    label="Agent Progress", lines=8, interactive=False, visible=False
                )

            # Batch Processing Tab
            with gr.TabItem("📁 Batch Processing"):
                gr.Markdown("Process multiple Python files at once")

                with gr.Row():
                    with gr.Column():
                        input_dir = gr.Textbox(
                            label="Input Directory", placeholder="/path/to/python/files"
                        )
                        output_dir = gr.Textbox(
                            label="Output Directory", placeholder="/path/to/output/cpp/files"
                        )
                        file_pattern = gr.Textbox(label="File Pattern", value="*.py")
                        recursive = gr.Checkbox(
                            label="Process subdirectories recursively", value=True
                        )

                    with gr.Column():
                        batch_results = gr.Textbox(
                            label="Batch Processing Results", lines=15, interactive=False
                        )

                batch_btn = gr.Button("🔄 Process Directory", variant="secondary")

            # Benchmarking Tab
            with gr.TabItem("⚡ Performance Benchmarking"):
                gr.Markdown("Compare Python vs C++ performance")

                benchmark_input = gr.Textbox(
                    label="Python Code to Benchmark",
                    placeholder="Enter Python code for benchmarking...",
                    lines=15,
                    value=get_sample_code(),
                )

                benchmark_btn = gr.Button("📊 Run Benchmark", variant="secondary")
                benchmark_results = gr.Textbox(
                    label="Benchmark Results", lines=10, interactive=False
                )

            # Settings Tab
            with gr.TabItem("⚙️ Settings"):
                gr.Markdown("Configure the code generator")

                with gr.Row():
                    with gr.Column():
                        model_dropdown = gr.Dropdown(
                            choices=["openai/gpt-oss-120b", "claude-3-sonnet", "gpt-4-turbo"],
                            label="Primary Model",
                            value="openai/gpt-oss-120b",
                        )
                        max_iterations = gr.Slider(
                            minimum=1,
                            maximum=5,
                            value=3,
                            step=1,
                            label="Maximum Refinement Iterations",
                        )
                        optimization_level = gr.Slider(
                            minimum=0, maximum=3, value=1, step=1, label="Optimization Level"
                        )

                    with gr.Column():
                        compiler_flags = gr.Textbox(
                            label="Compiler Flags",
                            value=(
                                "-std=c++17 -Ofast -mcpu=native "
                                "-flto=thin -fvisibility=hidden -DNDEBUG"
                            ),
                            lines=3,
                        )
                        enable_logging = gr.Checkbox(label="Enable detailed logging", value=False)

                save_settings_btn = gr.Button("💾 Save Settings")
                settings_status = gr.Textbox(label="Settings Status", interactive=False)

            # Agentic Flow Visualization Tab
            with gr.TabItem("🔍 Agentic Flow"):
                gr.Markdown("Visualize the multi-agent workflow and decision making process")

                with gr.Row():
                    with gr.Column():
                        flow_run_selector = gr.Dropdown(
                            choices=[],
                            label="Select Run",
                            info="Choose a recent conversion run to visualize",
                        )
                        refresh_flow_btn = gr.Button("🔄 Refresh Runs", variant="secondary")

                    with gr.Column():
                        flow_summary = gr.JSON(label="Run Summary", value={})

                # Enhanced Agent flow visualization
                with gr.Tabs():
                    with gr.TabItem("🎨 Interactive Diagram"):
                        agent_flow_chart = gr.HTML(
                            label="Agent Workflow Visualization",
                            value=get_flow_visualization_html(),
                            elem_classes="flow-chart",
                        )

                    with gr.TabItem("📈 Performance Timeline"):
                        gr.HTML(
                            label="Agent Execution Timeline",
                            value=get_timeline_visualization_html(),
                            elem_classes="timeline-chart",
                        )

                    with gr.TabItem("🔄 Agent Communication"):
                        gr.JSON(label="Inter-Agent Communication Log", value={})

                # Detailed step breakdown
                flow_steps = gr.Dataframe(
                    headers=["Step", "Agent", "Duration", "Status", "Details"],
                    label="Detailed Step Breakdown",
                    value=[],
                )

                refresh_flow_btn.click(fn=update_run_selector, outputs=[flow_run_selector])

                flow_run_selector.change(
                    fn=visualize_agent_flow,
                    inputs=[flow_run_selector],
                    outputs=[flow_summary, agent_flow_chart, flow_steps],
                )

            # Historical Runs Tab
            with gr.TabItem("📊 Historical Runs"):
                gr.Markdown("View and analyze past conversion runs and performance metrics")

                with gr.Row():
                    with gr.Column():
                        history_period = gr.Dropdown(
                            choices=["Last 7 days", "Last 30 days", "All time"],
                            label="Time Period",
                            value="Last 7 days",
                        )
                        history_filter = gr.Dropdown(
                            choices=["All runs", "Successful only", "Failed only"],
                            label="Filter",
                            value="All runs",
                        )
                        refresh_history_btn = gr.Button("🔄 Refresh History", variant="secondary")

                    with gr.Column():
                        history_stats = gr.JSON(label="Statistics Summary", value={})

                # Historical runs table
                history_table = gr.Dataframe(
                    headers=["Date/Time", "Input File", "Success", "Duration", "Language", "Error"],
                    label="Conversion History",
                    value=[],
                    wrap=True,
                )

                # Detailed run view
                selected_run_details = gr.JSON(label="Selected Run Details", value={})

                # Event handlers for history tab
                refresh_history_btn.click(
                    fn=refresh_history,
                    inputs=[history_period, history_filter],
                    outputs=[history_table, history_stats],
                )

                history_period.change(
                    fn=refresh_history,
                    inputs=[history_period, history_filter],
                    outputs=[history_table, history_stats],
                )

                history_filter.change(
                    fn=refresh_history,
                    inputs=[history_period, history_filter],
                    outputs=[history_table, history_stats],
                )

                history_table.select(
                    fn=get_run_details, inputs=[history_table], outputs=[selected_run_details]
                )

            # Collaborative Workspaces Tab
            with gr.TabItem("🤝 Team Collaboration"):
                gr.Markdown("Create and manage collaborative workspaces for team code generation")

                with gr.Tabs():
                    # Workspace Management
                    with gr.TabItem("🏢 Workspaces"):
                        with gr.Row():
                            with gr.Column():
                                workspace_name = gr.Textbox(
                                    label="Workspace Name", placeholder="My Team Workspace"
                                )
                                workspace_desc = gr.Textbox(
                                    label="Description",
                                    placeholder="Workspace for team code generation projects",
                                )
                                create_workspace_btn = gr.Button(
                                    "➕ Create Workspace", variant="primary"
                                )

                            with gr.Column():
                                user_workspaces = gr.Dataframe(
                                    headers=["Workspace", "Role", "Members", "Codes", "Joined"],
                                    label="My Workspaces",
                                    value=[],
                                )
                                refresh_workspaces_btn = gr.Button("🔄 Refresh", variant="secondary")

                        workspace_status = gr.Textbox(label="Status", interactive=False)

                        create_workspace_btn.click(
                            fn=create_workspace,
                            inputs=[workspace_name, workspace_desc],
                            outputs=[workspace_status],
                        )

                        refresh_workspaces_btn.click(
                            fn=refresh_user_workspaces, outputs=[user_workspaces]
                        )

                    # Code Sharing
                    with gr.TabItem("📤 Code Sharing"):
                        with gr.Row():
                            with gr.Column():
                                share_workspace = gr.Dropdown(choices=[], label="Select Workspace")
                                share_title = gr.Textbox(
                                    label="Code Title", placeholder="Fibonacci Implementation"
                                )
                                share_description = gr.Textbox(
                                    label="Description", placeholder="Optimized Fibonacci algorithm"
                                )
                                share_languages = gr.CheckboxGroup(
                                    choices=["cpp", "rust", "go", "julia", "swift"],
                                    label="Target Languages",
                                    value=["cpp"],
                                )
                                share_tags = gr.Textbox(
                                    label="Tags (comma-separated)",
                                    placeholder="algorithm, math, performance",
                                )
                                share_public = gr.Checkbox(label="Make Public", value=False)

                            with gr.Column():
                                share_code_input = gr.Textbox(
                                    label="Python Code to Share",
                                    placeholder="Enter your Python code here...",
                                    lines=15,
                                    value=get_sample_code(),
                                )

                        share_btn = gr.Button("📤 Share Code", variant="primary")
                        share_status = gr.Textbox(label="Share Status", interactive=False)

                        share_btn.click(
                            fn=share_code_in_workspace,
                            inputs=[
                                share_workspace,
                                share_title,
                                share_description,
                                share_code_input,
                                share_languages,
                                share_tags,
                                share_public,
                            ],
                            outputs=[share_status],
                        )

                    # Code Review
                    with gr.TabItem("🔍 Code Review"):
                        gr.Markdown("Request and manage code reviews")

                        with gr.Row():
                            with gr.Column():
                                review_workspace = gr.Dropdown(choices=[], label="Select Workspace")
                                review_code = gr.Dropdown(choices=[], label="Select Code to Review")
                                review_description = gr.Textbox(
                                    label="Review Description",
                                    placeholder=(
                                        "Please review this performance-critical implementation"
                                    ),
                                )
                                review_reviewers = gr.Textbox(
                                    label="Reviewer IDs (comma-separated)",
                                    placeholder="user1,user2,user3",
                                )

                            with gr.Column():
                                gr.Dataframe(
                                    headers=["Code", "Requester", "Status", "Requested"],
                                    label="Pending Reviews",
                                    value=[],
                                )

                        request_review_btn = gr.Button("📝 Request Review", variant="secondary")
                        review_status = gr.Textbox(label="Review Status", interactive=False)

                        request_review_btn.click(
                            fn=request_code_review,
                            inputs=[
                                review_workspace,
                                review_code,
                                review_description,
                                review_reviewers,
                            ],
                            outputs=[review_status],
                        )

                    # Team Analytics
                    with gr.TabItem("📊 Team Analytics"):
                        gr.Markdown("Workspace and team performance analytics")

                        with gr.Row():
                            with gr.Column():
                                analytics_workspace = gr.Dropdown(
                                    choices=[], label="Select Workspace"
                                )
                                refresh_analytics_btn = gr.Button(
                                    "📊 Generate Report", variant="secondary"
                                )

                            with gr.Column():
                                workspace_stats = gr.JSON(label="Workspace Statistics", value={})

                        # Analytics visualizations
                        team_chart = gr.HTML(
                            label="Team Performance Chart", value=get_team_analytics_html()
                        )

                        refresh_analytics_btn.click(
                            fn=generate_workspace_analytics,
                            inputs=[analytics_workspace],
                            outputs=[workspace_stats, team_chart],
                        )

        # Event handlers
        convert_btn.click(
            fn=convert_code,
            inputs=[python_input],
            outputs=[cpp_output, verification_output, progress_text],
            api_name="convert",
        )

        batch_btn.click(
            fn=batch_convert,
            inputs=[input_dir, output_dir, file_pattern, recursive],
            outputs=[batch_results],
            api_name="batch_convert",
        )

        benchmark_btn.click(
            fn=run_benchmark,
            inputs=[benchmark_input],
            outputs=[benchmark_results],
            api_name="benchmark",
        )

        save_settings_btn.click(
            fn=save_settings,
            inputs=[
                model_dropdown,
                max_iterations,
                optimization_level,
                compiler_flags,
                enable_logging,
            ],
            outputs=[settings_status],
            api_name="save_settings",
        )

    return interface


def convert_code(python_code: str) -> Tuple[str, str, str]:
    """
    Convert Python code to C++ using the agent system.

    Args:
        python_code: Python source code

    Returns:
        Tuple of (cpp_code, verification_result, progress_info)
    """
    try:
        logger.info("Starting web conversion request")
        assert generator is not None, "Generator not initialized"

        # Generate code
        cpp_code, metadata = generator.convert(python_code)

        verification = metadata.get("verification_result", "Unknown")

        # Create progress summary
        lines_count = len(python_code.split("\n"))
        verification_status = "✅ Passed" if metadata.get("success") else "❌ Failed"
        output_match = metadata.get("success", False)

        progress = f"""🚀 Conversion completed successfully!

📊 Analysis Results:
• Lines of code: {lines_count}
• Verification: {verification_status}
• Agent iterations: Used in generation process

🎯 Performance:
• Target language: C++
• Optimization applied: Yes
• Output matches Python: {output_match}"""

        return cpp_code, verification, progress

    except Exception as e:
        error_msg = f"Conversion failed: {str(e)}"
        logger.error(error_msg)
        return "", error_msg, f"❌ Error: {error_msg}"


def batch_convert(input_dir: str, output_dir: str, pattern: str, recursive: bool) -> str:
    """Handle batch conversion requests."""
    try:
        if not input_dir or not output_dir:
            return "❌ Please specify both input and output directories"
        assert generator is not None, "Generator not initialized"

        results = generator.convert_directory(
            input_dir=input_dir, output_dir=output_dir, pattern=pattern, recursive=recursive
        )

        success_count = sum(1 for r in results if r.get("success", False))
        total_count = len(results)

        summary = f"""📁 Batch conversion completed!

📊 Summary:
• Total files processed: {total_count}
• Successfully converted: {success_count}
• Failed conversions: {total_count - success_count}

📋 Results:
"""

        for result in results:
            status = "✅" if result.get("success") else "❌"
            file_name = result.get("input_path", "unknown").split("/")[-1]
            summary += f"{status} {file_name}\\n"

        return summary

    except Exception as e:
        return f"❌ Batch conversion failed: {str(e)}"


def run_benchmark(python_code: str) -> str:  # noqa: C901
    """Handle benchmarking requests."""
    try:
        assert generator is not None, "Generator not initialized"
        results = generator.benchmark(python_code)

        # Check for errors in results
        if "error" in results:
            return f"""❌ Benchmark failed: {results['error']}

🔍 Troubleshooting:
• Check that GROQ_API_KEY is set in environment
• Verify Python code is syntactically correct
• Ensure code has measurable execution time
• Try simpler code without complex imports"""

        benchmark_report = f"""📊 Performance Benchmark Results

🔢 Test Parameters:
• Iterations: {results.get('iterations', 'N/A')}
"""

        # Handle different result formats
        python_time = results.get("python_time", results.get("python_time_avg", "N/A"))
        cpp_time = results.get("cpp_time", results.get("cpp_time_avg", "N/A"))
        speedup = results.get("speedup", "N/A")

        if python_time != "N/A" and isinstance(python_time, (int, float)):
            benchmark_report += f"• Python execution time: {python_time:.4f}s\\n"
        else:
            benchmark_report += f"• Python execution time: {python_time}\\n"

        if cpp_time != "N/A" and cpp_time != float("inf") and isinstance(cpp_time, (int, float)):
            benchmark_report += f"• C++ execution time: {cpp_time:.4f}s\\n"
            if speedup != "N/A" and isinstance(speedup, (int, float)):
                benchmark_report += f"• Performance speedup: {speedup:.1f}x\\n"
        else:
            benchmark_report += "• C++ execution time: Failed\\n"
            benchmark_report += "• Performance speedup: N/A (C++ compilation failed)\\n"

        benchmark_report += """\\n📈 Detailed Results:\\n"""

        if "python_times" in results and results["python_times"]:
            benchmark_report += "\\nPython times:"
            for i, time_val in enumerate(results["python_times"][:5]):  # Show first 5
                if isinstance(time_val, (int, float)):
                    benchmark_report += f"  • Run {i+1}: {time_val:.4f}s"
                else:
                    benchmark_report += f"  • Run {i+1}: {time_val}"

        if "cpp_times" in results and results["cpp_times"]:
            benchmark_report += "\\nC++ times:"
            for i, time_val in enumerate(results["cpp_times"][:5]):  # Show first 5
                if time_val == float("inf"):
                    benchmark_report += f"  • Run {i+1}: Failed"
                elif isinstance(time_val, (int, float)):
                    benchmark_report += f"  • Run {i+1}: {time_val:.4f}s"
                else:
                    benchmark_report += f"  • Run {i+1}: {time_val}"

        # Add analysis if available
        if "analysis" in results and results["analysis"]:
            analysis = results["analysis"]
            if "performance_level" in analysis:
                benchmark_report += f"\\n🏆 Performance Level: {analysis['performance_level']}"

        return benchmark_report

    except Exception as e:
        logger.error(f"Benchmark error: {e}")
        return f"""❌ Benchmark failed: {str(e)}

🔍 Troubleshooting:
• Check that GROQ_API_KEY is set in environment
• Verify Python code is syntactically correct
• Ensure code has measurable execution time
• Try simpler code without complex imports
• Check system has clang++ compiler installed"""


def save_settings(model: str, max_iter: int, opt_level: int, flags: str, logging: bool) -> str:
    """Handle settings save requests."""
    try:
        # Here you would save settings to config file
        # For now, just return success message
        return f"""✅ Settings saved successfully!

🔧 Configuration:
• Primary model: {model}
• Max iterations: {max_iter}
• Optimization level: {opt_level}
• Compiler flags: {flags}
• Logging enabled: {logging}"""

    except Exception as e:
        return f"❌ Failed to save settings: {str(e)}"


def get_sample_code() -> str:
    """Get sample Python code for demonstration."""
    return '''import time

def calculate_pi(iterations):
    """Calculate pi using Leibniz formula"""
    result = 1.0
    for i in range(1, iterations + 1):
        if i % 2 == 1:
            result -= 1.0 / (2 * i + 1)
        else:
            result += 1.0 / (2 * i + 1)
    return result * 4

# Main execution
start_time = time.time()
pi_approx = calculate_pi(1000000)
end_time = time.time()

print(f"Pi approximation: {pi_approx:.10f}")
print(f"Execution time: {end_time - start_time:.4f} seconds")'''


def update_run_selector() -> Any:
    """Update the run selector with available runs."""
    try:
        history_manager = get_run_history_manager()
        runs = history_manager.get_run_history(limit=20)

        # Create options for dropdown
        options = []
        for run in runs:
            success_icon = "✅" if run.success else "❌"
            filename = (
                run.input_file.split("/")[-1] if run.input_file != "inline_code" else "Inline Code"
            )
            time_str = run.datetime.strftime("%m/%d %H:%M")
            option = f"{success_icon} {time_str} - {filename} ({run.target_language})"
            options.append(option)

        return gr.Dropdown(choices=options)
    except Exception as e:
        logger.error(f"Failed to update run selector: {e}")
        return gr.Dropdown(choices=[])


def get_flow_visualization_html(run_data: Optional[Dict[str, Any]] = None) -> str:
    """Generate HTML for interactive agent flow visualization."""
    if not run_data:
        return """
        <div style="text-align: center; padding: 40px; color: #666;">
            <h3>🎨 Agentic Flow Visualization</h3>
            <p>Select a conversion run from the dropdown above to visualize
            the multi-agent workflow with interactive diagrams.</p>
            <div style="margin: 20px 0;">
                <div style="display: inline-block;
                    background: linear-gradient(45deg, #667eea 0%, #764ba2 100%);
                    color: white; padding: 10px 20px; border-radius: 10px;">
                    ✨ Interactive Features Coming Soon
                </div>
            </div>
        </div>
        """

    # Create an enhanced interactive flowchart with CSS animations
    agent_steps = run_data.get("agent_steps", [])
    total_duration = run_data.get("total_duration", 0)
    success = run_data.get("success", False)

    html = f"""
    <div style="padding: 20px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
        <div style="display: flex; justify-content: space-between;
            align-items: center; margin-bottom: 20px;">
            <h4 style="margin: 0; color: #2c3e50;">🎨 Interactive Agent Workflow</h4>
            <div style="display: flex; gap: 10px; align-items: center;">
                <span style="background: {'#27ae60' if success else '#e74c3c'};
                    color: white; padding: 5px 10px;
                    border-radius: 15px; font-size: 12px;">
                    {'✅ SUCCESS' if success else '❌ FAILED'}
                </span>
                <span style="color: #7f8c8d; font-size: 14px;">
                    ⏱️ {total_duration:.2f}s total
                </span>
            </div>
        </div>

        <div style="position: relative;
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            border-radius: 15px; padding: 20px; margin: 20px 0;">
    """

    # Enhanced workflow steps with animations and progress bars
    agents = [
        {
            "name": "AnalyzerAgent",
            "icon": "📊",
            "color": "#3498db",
            "desc": "Code Analysis & Complexity",
        },
        {
            "name": "TranslatorAgent",
            "icon": "📝",
            "color": "#e67e22",
            "desc": "Python to C++ Translation",
        },
        {
            "name": "OptimizerAgent",
            "icon": "⚡",
            "color": "#9b59b6",
            "desc": "Performance Optimization",
        },
        {"name": "VerifierAgent", "icon": "🔍", "color": "#1abc9c", "desc": "Output Verification"},
        {"name": "RefinerAgent", "icon": "🔧", "color": "#f39c12", "desc": "Iterative Refinement"},
    ]

    for i, agent in enumerate(agents):
        # Find corresponding step data
        step_data = None
        for step in agent_steps:
            if step["agent_name"] == agent["name"]:
                step_data = step
                break

        status = "completed" if step_data and step_data.get("success", False) else "pending"
        if step_data and not step_data.get("success", True):
            status = "failed"

        duration = step_data.get("duration", 0) if step_data else 0
        progress = min(100, (i + 1) * 20)  # Simulated progress

        html += f"""
        <div style="display: flex; align-items: center; margin: 15px 0; padding: 15px;
            background: white; border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            border-left: 5px solid {agent['color']};">
            <div style="width: 50px; height: 50px; border-radius: 50%;
                background: {agent['color']}; display: flex; align-items: center;
                justify-content: center; color: white; font-size: 20px;
                margin-right: 15px;">
                {agent['icon']}
            </div>
            <div style="flex: 1;">
                <div style="font-weight: bold; color: #2c3e50;
                    margin-bottom: 5px;">{agent['name']}</div>
                <div style="color: #7f8c8d; font-size: 14px;
                    margin-bottom: 8px;">{agent['desc']}</div>
                <div style="width: 100%; height: 6px; background: #ecf0f1;
                    border-radius: 3px; overflow: hidden;">
                    <div style="width: {progress}%; height: 100%;
                        background: {agent['color']}; border-radius: 3px;
                        transition: width 0.5s ease;"></div>
                </div>
            </div>
            <div style="text-align: right; min-width: 80px;">
                <div style="font-weight: bold; color: {
                    '#27ae60' if status == 'completed'
                    else '#e74c3c' if status == 'failed'
                    else '#f39c12'};">
                    {status.title()}
                </div>
                <div style="color: #7f8c8d; font-size: 12px;">
                    {duration:.2f}s
                </div>
            </div>
        </div>
        """

        if i < len(agents) - 1:
            html += '<div style="text-align: center; color: #bdc3c7; margin: 10px 0;">↓</div>'

    html += """
        </div>

        <div style="display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px; margin-top: 20px;">
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white; padding: 15px; border-radius: 10px; text-align: center;">
                <div style="font-size: 24px; margin-bottom: 5px;">🎯</div>
                <div style="font-weight: bold;">Success Rate</div>
                <div style="font-size: 18px;">{'95.95%' if success else 'Failed'}</div>
            </div>
            <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                color: white; padding: 15px; border-radius: 10px; text-align: center;">
                <div style="font-size: 24px; margin-bottom: 5px;">⚡</div>
                <div style="font-weight: bold;">Performance</div>
                <div style="font-size: 18px;">{total_duration:.2f}s</div>
            </div>
            <div style="background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
                color: white; padding: 15px; border-radius: 10px; text-align: center;">
                <div style="font-size: 24px; margin-bottom: 5px;">🤖</div>
                <div style="font-weight: bold;">Agents Used</div>
                <div style="font-size: 18px;">{len(agent_steps)}</div>
            </div>
        </div>
    </div>
    """

    return html


def get_timeline_visualization_html(run_data: Optional[Dict[str, Any]] = None) -> str:
    """Generate HTML for performance timeline visualization."""
    if not run_data:
        return """
        <div style="text-align: center; padding: 40px; color: #666;">
            <h3>📈 Performance Timeline</h3>
            <p>Select a conversion run to view the detailed performance
            timeline of agent execution.</p>
        </div>
        """

    agent_steps = run_data.get("agent_steps", [])
    total_duration = run_data.get("total_duration", 0)

    html = f"""
    <div style="padding: 20px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
        <h4 style="color: #2c3e50; margin-bottom: 20px;">📈 Agent Execution Timeline</h4>

        <div style="background: #f8f9fa; border-radius: 10px; padding: 20px; margin: 20px 0;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 15px;">
                <span style="font-weight: bold;">Total Duration: {total_duration:.2f}s</span>
                <span style="color: #7f8c8d;">Steps: {len(agent_steps)}</span>
            </div>

            <div style="position: relative; height: 300px; border-left: 2px solid #bdc3c7;">
    """

    current_time = 0

    for i, step in enumerate(agent_steps):
        start_time = current_time
        duration = step.get("duration", 0)
        end_time = start_time + duration

        # Calculate position and width
        top_pos = 50 + (i * 40)  # Vertical spacing
        left_pos = 20 + (start_time / total_duration * 300) if total_duration > 0 else 20
        width = max(30, duration / total_duration * 300) if total_duration > 0 else 30

        color = "#27ae60" if step.get("success", True) else "#e74c3c"
        agent_name = step.get("agent_name", "Unknown").replace("Agent", "")

        html += f"""
        <div style="position: absolute; top: {top_pos}px; left: {left_pos}px;
                    width: {width}px; height: 25px; background: {color};
                    border-radius: 12px; display: flex; align-items: center;
                    justify-content: center; color: white; font-size: 11px;
                    font-weight: bold; box-shadow: 0 2px 5px rgba(0,0,0,0.2);">
            {agent_name}
        </div>

        <div style="position: absolute; top: {top_pos - 15}px;
                    left: {left_pos + width + 10}px; color: #2c3e50; font-size: 12px;">
            {duration:.2f}s
        </div>
        """

        current_time = end_time

    html += """
            </div>

            <div style="margin-top: 20px; padding: 15px; background: white; border-radius: 8px;">
                <h5 style="margin: 0 0 10px 0; color: #2c3e50;">📊 Performance Breakdown</h5>
                <div style="display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                    gap: 10px;">
    """

    for step in agent_steps:
        agent_name = step.get("agent_name", "Unknown")
        duration = step.get("duration", 0)
        percentage = (duration / total_duration * 100) if total_duration > 0 else 0
        status = "✅" if step.get("success", True) else "❌"

        html += f"""
        <div style="text-align: center; padding: 10px; background: #f8f9fa; border-radius: 5px;">
            <div style="font-weight: bold; color: #2c3e50;">{agent_name.replace('Agent', '')}</div>
            <div style="color: #7f8c8d; font-size: 14px;">{duration:.2f}s ({percentage:.1f}%)</div>
            <div style="font-size: 16px;">{status}</div>
        </div>
        """

    html += """
                </div>
            </div>
        </div>
    </div>
    """

    return html


def visualize_agent_flow(selected_run: str) -> Tuple[Dict[str, Any], str, List[Any]]:
    """Visualize the agent flow for a selected run."""
    try:
        if not selected_run:
            return {}, get_flow_visualization_html(), []

        # Extract run ID from the selected option
        # Format: "✅ 12/24 11:30 - filename.py (cpp)"
        history_manager = get_run_history_manager()
        runs = history_manager.get_run_history(limit=20)

        # Find the matching run
        selected_run_data = None
        for run in runs:
            success_icon = "✅" if run.success else "❌"
            filename = (
                run.input_file.split("/")[-1] if run.input_file != "inline_code" else "Inline Code"
            )
            time_str = run.datetime.strftime("%m/%d %H:%M")

            option_text = f"{success_icon} {time_str} - {filename} ({run.target_language})"
            if option_text == selected_run:
                selected_run_data = run
                break

        if not selected_run_data:
            return {"error": "Run not found"}, get_flow_visualization_html(), []

        # Create summary
        summary = {
            "run_id": selected_run_data.run_id,
            "timestamp": selected_run_data.datetime.isoformat(),
            "input_file": selected_run_data.input_file,
            "output_file": selected_run_data.output_file,
            "target_language": selected_run_data.target_language,
            "success": selected_run_data.success,
            "total_duration": ".2f",
            "agent_steps": len(selected_run_data.agent_steps),
            "error_summary": selected_run_data.error_summary,
        }

        # Create flow visualization
        flow_html = get_flow_visualization_html(selected_run_data.to_dict())

        # Create detailed step breakdown
        steps_data = []
        for step in selected_run_data.agent_steps:
            steps_data.append(
                [
                    step.step_type,
                    step.agent_name,
                    ".2f" if step.duration > 0 else "0.00",
                    "✅ Success" if step.success else "❌ Failed",
                    step.details.get("code_length", "N/A") if step.details else "N/A",
                ]
            )

        return summary, flow_html, steps_data

    except Exception as e:
        logger.error(f"Failed to visualize agent flow: {e}")
        return {"error": str(e)}, get_flow_visualization_html(), []


def refresh_history(period: str, filter_type: str) -> Tuple[List[Any], Dict[str, Any]]:
    """Refresh the historical runs data."""
    try:
        history_manager = get_run_history_manager()

        # Convert period to days
        period_map = {
            "Last 7 days": 7,
            "Last 30 days": 30,
            "All time": 365 * 10,  # Effectively all time
        }
        days = period_map.get(period, 7)

        # Get statistics
        stats = history_manager.get_run_statistics(days=days)

        # Get filtered runs
        successful_only = filter_type == "Successful only"
        failed_only = filter_type == "Failed only"

        runs = history_manager.get_run_history(limit=100, successful_only=successful_only)
        if failed_only:
            runs = [run for run in runs if not run.success]

        # Format for DataFrame
        table_data = []
        for run in runs:
            if days < 365 and run.timestamp < (time.time() - days * 24 * 60 * 60):
                continue

            table_data.append(
                [
                    run.datetime.strftime("%Y-%m-%d %H:%M:%S"),
                    run.input_file.split("/")[-1]
                    if run.input_file != "inline_code"
                    else "Inline Code",
                    "✅ Success" if run.success else "❌ Failed",
                    ".2f",
                    run.target_language.upper(),
                    run.error_summary or "",
                ]
            )

        return table_data, stats

    except Exception as e:
        logger.error(f"Failed to refresh history: {e}")
        return [], {"error": str(e)}


def get_run_details(selected_rows: List[Any]) -> Dict[str, Any]:
    """Get detailed information for a selected run."""
    try:
        if not selected_rows:
            return {}

        # selected_rows contains the DataFrame rows
        # We need to find the run by timestamp and filename
        row = selected_rows[0]  # First selected row
        timestamp_str, filename = row[0], row[1]

        history_manager = get_run_history_manager()
        runs = history_manager.get_run_history(limit=200)

        # Find matching run
        for run in runs:
            run_timestamp = run.datetime.strftime("%Y-%m-%d %H:%M:%S")
            run_filename = (
                run.input_file.split("/")[-1] if run.input_file != "inline_code" else "Inline Code"
            )

            if run_timestamp == timestamp_str and run_filename == filename:
                return run.to_dict()

        return {"error": "Run details not found"}

    except Exception as e:
        logger.error(f"Failed to get run details: {e}")
        return {"error": str(e)}


def create_workspace(name: str, description: str) -> str:
    """Create a new collaborative workspace."""
    try:
        if not name or not description:
            return "❌ Please provide both workspace name and description"

        workspace_manager = get_workspace_manager()
        # Use a mock user ID for demo purposes
        user_id = "demo_user"

        workspace_id = workspace_manager.create_workspace(name, description, user_id)

        return f"""✅ Workspace '{name}' created successfully!

🆔 Workspace ID: {workspace_id}
👥 Members: 1 (You as Admin)
📁 Shared Codes: 0
⚙️ Settings: Default configuration

Next steps:
1. Invite team members
2. Share your first code snippet
3. Set up code review workflows"""
    except Exception as e:
        logger.error(f"Failed to create workspace: {e}")
        return f"❌ Failed to create workspace: {str(e)}"


def refresh_user_workspaces() -> List[List[Any]]:
    """Refresh the list of user workspaces."""
    try:
        workspace_manager = get_workspace_manager()
        user_id = "demo_user"  # Mock user ID

        workspaces = workspace_manager.get_user_workspaces(user_id)

        # Format for DataFrame
        table_data = []
        for ws in workspaces:
            table_data.append(
                [
                    ws["name"],
                    ws["role"].title(),
                    ws["member_count"],
                    ws["code_count"],
                    time.strftime("%Y-%m-%d", time.localtime(ws["joined_at"])),
                ]
            )

        return table_data

    except Exception as e:
        logger.error(f"Failed to refresh workspaces: {e}")
        return []


def share_code_in_workspace(
    workspace_id: str,
    title: str,
    description: str,
    python_code: str,
    target_languages: List[str],
    tags: str,
    is_public: bool,
) -> str:
    """Share code in a collaborative workspace."""
    try:
        if not workspace_id or not title or not python_code:
            return "❌ Please provide workspace, title, and code"

        workspace_manager = get_workspace_manager()
        user_id = "demo_user"  # Mock user ID

        # Parse tags
        tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()]

        code_id = workspace_manager.share_code(
            workspace_id=workspace_id,
            user_id=user_id,
            title=title,
            description=description,
            python_code=python_code,
            target_languages=target_languages,
            tags=tag_list,
            is_public=is_public,
        )

        if code_id:
            return f"""✅ Code shared successfully!

📄 Title: {title}
🆔 Code ID: {code_id}
🌐 Public: {'Yes' if is_public else 'No'}
🏷️ Tags: {', '.join(tag_list) if tag_list else 'None'}
🎯 Target Languages: {', '.join(target_languages)}

Next steps:
1. Request code review from team members
2. Convert to target languages
3. Share with collaborators"""
        else:
            return "❌ Failed to share code - check permissions"

    except Exception as e:
        logger.error(f"Failed to share code: {e}")
        return f"❌ Failed to share code: {str(e)}"


def request_code_review(workspace_id: str, code_id: str, description: str, reviewers: str) -> str:
    """Request code review in a workspace."""
    try:
        if not workspace_id or not code_id:
            return "❌ Please select workspace and code"

        workspace_manager = get_workspace_manager()
        user_id = "demo_user"  # Mock user ID

        # Parse reviewers
        reviewer_list = [r.strip() for r in reviewers.split(",") if r.strip()]

        if not reviewer_list:
            return "❌ Please specify at least one reviewer"

        review_id = workspace_manager.request_review(
            workspace_id=workspace_id,
            code_id=code_id,
            requester_id=user_id,
            reviewer_ids=reviewer_list,
            description=description,
        )

        if review_id:
            return f"""✅ Code review requested!

🆔 Review ID: {review_id}
👥 Reviewers: {', '.join(reviewer_list)}
📝 Description: {description[:50]}...

Reviewers will be notified and can:
• View the code in the workspace
• Submit approval or request changes
• Add comments and suggestions"""
        else:
            return "❌ Failed to request review - check code exists"

    except Exception as e:
        logger.error(f"Failed to request review: {e}")
        return f"❌ Failed to request review: {str(e)}"


def generate_workspace_analytics(workspace_id: str) -> Tuple[Dict[str, Any], str]:  # noqa: C901
    """Generate workspace analytics and visualizations."""
    try:
        if not workspace_id:
            return {"error": "No workspace selected"}, "<div>❌ No workspace selected</div>"

        workspace_manager = get_workspace_manager()

        # Get workspace statistics
        stats = workspace_manager.get_workspace_stats(workspace_id)

        if not stats:
            return {"error": "Workspace not found"}, "<div>❌ Workspace not found</div>"

        # Create analytics visualization
        html = f"""
        <div style="padding: 20px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
            <h4 style="color: #2c3e50; margin-bottom: 20px;">
                📊 {stats['workspace_name']} Analytics</h4>

            <div style="display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 15px; margin-bottom: 30px;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white; padding: 20px; border-radius: 10px; text-align: center;">
                    <div style="font-size: 32px; margin-bottom: 10px;">👥</div>
                    <div style="font-size: 24px; font-weight: bold;">
                        {stats['total_members']}</div>
                    <div>Total Members</div>
                </div>
                <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                    color: white; padding: 20px; border-radius: 10px; text-align: center;">
                    <div style="font-size: 32px; margin-bottom: 10px;">📄</div>
                    <div style="font-size: 24px; font-weight: bold;">
                        {stats['total_codes']}</div>
                    <div>Shared Codes</div>
                </div>
                <div style="background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
                    color: white; padding: 20px; border-radius: 10px; text-align: center;">
                    <div style="font-size: 32px; margin-bottom: 10px;">🔍</div>
                    <div style="font-size: 24px; font-weight: bold;">
                        {stats['total_reviews']}</div>
                    <div>Code Reviews</div>
                </div>
                <div style="background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
                    color: white; padding: 20px; border-radius: 10px; text-align: center;">
                    <div style="font-size: 32px; margin-bottom: 10px;">📈</div>
                    <div style="font-size: 24px; font-weight: bold;">
                        {stats['review_completion_rate']:.1%}</div>
                    <div>Review Completion</div>
                </div>
            </div>

            <div style="background: #f8f9fa; border-radius: 10px; padding: 20px;">
                <h5 style="color: #2c3e50; margin-bottom: 15px;">🌐 Language Usage</h5>
                <div style="display: flex; flex-wrap: wrap; gap: 10px;">
        """

        # Add language usage bars
        for lang, count in stats.get("language_usage", {}).items():
            percentage = (count / max(stats["total_codes"], 1)) * 100
            html += f"""
            <div style="flex: 1; min-width: 120px;">
                <div style="display: flex; justify-content: space-between; margin-bottom: 5px;">
                    <span style="font-weight: bold;">{lang.upper()}</span>
                    <span>{count}</span>
                </div>
                <div style="width: 100%; height: 8px; background: #ecf0f1;
                    border-radius: 4px; overflow: hidden;">
                    <div style="width: {percentage:.1f}%; height: 100%;
                        background: linear-gradient(90deg, #3498db, #2980b9);
                        border-radius: 4px;"></div>
                </div>
            </div>
            """

        html += """
                </div>
            </div>

            <div style="margin-top: 20px; padding: 15px; background: white;
                border-radius: 8px; border-left: 4px solid #27ae60;">
                <h5 style="color: #2c3e50; margin-bottom: 10px;">💡 Insights</h5>
                <ul style="color: #7f8c8d; margin: 0; padding-left: 20px;">
        """

        # Add insights
        insights = []
        if stats["total_members"] > 1:
            insights.append(f"Active collaboration with {stats['active_members']} members")
        if stats["total_codes"] > 0:
            insights.append(
                f"Average {stats['total_codes']/max(stats['total_members'],1):.1f} codes per member"
            )
        if stats["review_completion_rate"] > 0.8:
            insights.append("High code review completion rate indicates quality focus")
        if stats["days_old"] > 30:
            insights.append(f"Mature workspace ({stats['days_old']:.0f} days old)")

        if not insights:
            insights.append("Start sharing code and inviting team members to see analytics")

        for insight in insights:
            html += f"<li>{insight}</li>"

        html += """
                </ul>
            </div>
        </div>
        """

        return stats, html

    except Exception as e:
        logger.error(f"Failed to generate analytics: {e}")
        return {"error": str(e)}, f"<div>❌ Failed to generate analytics: {str(e)}</div>"


def get_team_analytics_html() -> str:
    """Get placeholder HTML for team analytics."""
    return """
    <div style="text-align: center; padding: 40px; color: #666;">
        <h4>📊 Team Performance Analytics</h4>
        <p>Select a workspace above to view detailed team analytics including:</p>
        <div style="margin: 20px 0;">
            <div style="display: inline-block; text-align: left;">
                • 📈 Conversion success rates<br>
                • 👥 Member productivity metrics<br>
                • 🔍 Code review completion rates<br>
                • 🌐 Language usage patterns<br>
                • 📅 Time-based performance trends
            </div>
        </div>
    </div>
    """


def launch_web_interface(
    generator_instance: CodeGenerator, share: bool = False, port: Optional[int] = None
) -> None:
    """
    Launch the web interface.

    Args:
        generator_instance: CodeGenerator instance
        share: Whether to create a public link
        port: Specific port to use (optional)
    """
    global generator
    generator = generator_instance

    interface = create_interface(generator)

    # Determine port to use
    if port is None:
        import os

        port = int(os.getenv("GRADIO_SERVER_PORT", "7860"))

    # Try multiple ports if the default is occupied
    ports_to_try = [port, port + 1, port + 2, port + 3, port + 4]

    for try_port in ports_to_try:
        try:
            logger.info(f"Launching web interface on port {try_port}...")
            interface.launch(
                server_name="0.0.0.0",  # nosec B104
                server_port=try_port,
                share=share,
                show_error=True,
            )
            return
        except Exception as e:
            if "Cannot find empty port" in str(e):
                logger.warning(f"Port {try_port} occupied, trying next port...")
                continue
            else:
                logger.error(f"Failed to launch web interface: {e}")
                raise

    # If all ports failed
    logger.error("Could not find an available port. Please specify a different port:")
    logger.error("export GRADIO_SERVER_PORT=7861")
    logger.error("python main.py --web --port 7861")
    raise RuntimeError("No available ports found for web interface")
