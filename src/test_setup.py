from dotenv import load_dotenv
load_dotenv()

from langfuse import get_client
from langchain_openai import ChatOpenAI

langfuse = get_client()
print("Langfuse connected:", langfuse.auth_check())

llm = ChatOpenAI(model="gpt-4o")
print(llm.invoke("Say hello in one line").content)