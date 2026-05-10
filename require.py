import subprocess
import sys

def generate_requirements(filename="requirements.txt"):
    try:
        # 执行 pip freeze 命令
        result = subprocess.run([sys.executable, "-m", "pip", "freeze"], 
                                capture_output=True, text=True, check=True)
        
        # 将输出写入文件
        with open(filename, "w") as f:
            f.write(result.stdout)
        
        print(f"依赖已成功写入 {filename}")
    except subprocess.CalledProcessError as e:
        print(f"发生错误: {e.stderr}")

if __name__ == "__main__":
    generate_requirements()