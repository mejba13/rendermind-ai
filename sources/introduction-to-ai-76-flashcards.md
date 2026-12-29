# Introduction to AI — 76 Flashcards

Term list: https://app.notion.com/p/43c862fecd25810eab5bdf9370a4f62b (snapshot 2026-12-20, titles only).
Definitions: supplementary content written by Claude at the product owner's request on 2026-12-30. They are not part of the Notion page and need human review.

## Chapter 1: What AI is

1. **Artificial Intelligence (AI)** — The field of building computer systems that perform tasks normally associated with human intelligence, such as reasoning, learning, perceiving and using language.
2. **Machine Learning (ML)** — A branch of AI in which systems learn patterns from data and use them to make predictions or decisions, instead of following only hand-written rules.
3. **Algorithm** — A finite sequence of well-defined steps that solves a problem or performs a computation.
4. **Data Science** — The practice of extracting useful knowledge from data by combining statistics, programming and subject knowledge.
5. **Statistical Inference** — Drawing conclusions about a larger population from a sample of data, while measuring how uncertain those conclusions are.
6. **Narrow AI** — AI built for a specific task or limited set of tasks, such as filtering spam or recognising faces. It cannot transfer its skill to unrelated problems.
7. **Semi-Strong AI** — An informal label for systems that handle many different tasks and can seem human in conversation, yet still fall short of general human-level intelligence. It is not a standard technical category.
8. **Turing Test** — A test proposed by Alan Turing in 1950: if a human judge cannot reliably tell a machine from a person through text conversation, the machine passes. It tests behaviour, not understanding.
9. **Artificial General Intelligence (AGI)** — A hypothetical AI that could learn and perform any intellectual task a human can, across all domains. There is no agreed test for it.

## Chapter 2: Data

10. **Structured Data** — Data organised in a fixed format, such as rows and columns, which makes it easy to search and analyse.
11. **Unstructured Data** — Data whose content does not follow a predefined model, such as rows and columns. Free text, images, audio and video are examples.
12. **Labeled Data** — Data in which each example is paired with the correct answer, such as a photo tagged "cat".
13. **Unlabeled Data** — Raw data with no answers attached. It is usually more plentiful and cheaper to collect than labeled data.
14. **Manual Labeling** — People adding the correct tags or answers to data by hand. It can be accurate, but it is slow and costly.
15. **Metadata** — Data that describes other data, such as the date, location and camera model stored with a photo.
19. **"Garbage In, Garbage Out" (GIGO)** — The principle that poor-quality input produces poor-quality output, however good the model is.

## Chapter 3: How machines learn

16. **Supervised Learning** — Training a model on labeled examples so that it learns to predict the right output for new inputs.
17. **Unsupervised Learning** — Finding structure in unlabeled data, for example by grouping similar customers together.
18. **Reinforcement Learning** — Training an agent by trial and error: it takes actions in an environment and learns to maximise the reward it receives over time.

## Chapter 4: Neural networks

20. **Deep Learning** — Machine learning that uses neural networks with many layers, which learn increasingly abstract features from data.
21. **Artificial Neural Network (ANN)** — A model made of connected layers of simple computing units, loosely inspired by the brain.
22. **Input Layer** — The first layer of a neural network. It receives the raw data, such as the pixel values of an image.
23. **Hidden Layers** — The layers between input and output. They transform the data step by step into useful features.
24. **Output Layer** — The final layer of a neural network. It produces the result, such as a probability for each class.
25. **Neurons (Nodes)** — The basic units of a neural network. A typical one combines its inputs into a weighted sum, adds a bias and applies an activation function.
26. **Activation** — The output value of a neuron after its activation function is applied. Non-linear activation functions let a network learn complex patterns.
27. **Weights and Biases** — The numbers a network adjusts during training. Weights set how strongly each input counts, and biases shift the result.

## Chapter 5: Branches and generators

28. **Robotics** — The field of designing and building machines that sense and act in the physical world. AI can help them perceive, plan and move.
29. **Computer Vision** — The field of AI that enables computers to extract information from images and video.
30. **Convolutional Neural Networks (CNNs)** — Neural networks that slide small learned filters across an image to detect patterns such as edges, textures and shapes.
31. **Generative Adversarial Networks (GANs)** — Two networks trained against each other: a generator creates fake samples, and a discriminator tries to tell them from real ones.
32. **Generative AI** — AI that creates new content, such as text, images, audio, video or code, based on patterns learned from data.
33. **Language Model** — A model that assigns probabilities to sequences of words or tokens, so it can predict which text is likely.
34. **Large Language Models (LLMs)** — Language models with a very large number of parameters, trained on vast amounts of text, that can understand and generate language for many tasks.
35. **Diffusion Models** — Generative models that learn to remove noise step by step, turning random noise into an image or other data.
36. **Hybrid Models** — Systems that combine two or more AI approaches, such as neural networks with rule-based logic, to use the strengths of each.

## Chapter 6: The story of language AI

37. **Natural Language Processing (NLP)** — The field of AI concerned with enabling computers to process, interpret and generate human language.
38. **Rule-Based NLP (1950s)** — Early language systems, beginning in the 1950s, that relied on hand-written grammar rules and dictionaries.
39. **Statistical NLP (1980s-90s)** — An approach that rose in the late 1980s and 1990s and learned probabilities from large text collections instead of relying on hand-written rules.
40. **Vector Embeddings** — Lists of numbers that represent items such as words, so that items with similar meaning sit close together in space.
41. **Neural Networks in NLP** — The use of neural networks to learn language patterns directly from text, which reduced the need for hand-designed features.
42. **Masked Language Models** — Models trained to fill in hidden words using the context on both sides. BERT is a well-known example.
43. **Autoregressive Models** — Models that generate a sequence one token at a time, each predicted from the tokens before it. GPT models work this way.
44. **LLM Scalability** — How well language models can grow. More parameters, data and computing power tend to improve average performance, but they also raise the cost.
45. **N-Gram Models** — Simple language models that predict the next word from only the previous few words, using counts from text.
46. **Recurrent Neural Networks (RNNs)** — Networks that read a sequence one step at a time and carry a hidden state forward as memory. They struggle with long sequences.
47. **Long Short-Term Memory (LSTM)** — A type of RNN with gates that control what to keep, forget and output, so it remembers information over longer spans.
48. **Transformers** — A neural network architecture introduced in 2017 that relies on attention and processes the tokens of a sequence in parallel during training. It underlies most modern LLMs.
49. **Attention Mechanism** — A method that lets a model decide how much weight to give each token it can see while it processes a token.

## Chapter 7: Building and using models

50. **Model Design** — Choosing the architecture, size and training settings of a model to suit its task and budget.
51. **Dataset Engineering** — Collecting, cleaning, filtering and organising the data used to train or adapt a model.
52. **Pretraining** — The first, large-scale training stage, in which a model learns general patterns from huge amounts of mostly unlabeled data.
53. **Post-Training** — Further training after pretraining, such as instruction tuning and learning from human feedback, that aims to make a model more helpful and safe.
54. **Final Testing** — Evaluating the finished model on data it has not seen, to check quality, safety and reliability before release.
55. **Prompt Engineering** — Designing the instructions, context and examples given to a model to get better results, without changing the model itself.
56. **Retrieval-Augmented Generation (RAG)** — Retrieving relevant documents first and adding them to the prompt, so the model can base its answer on that information.
57. **Fine-Tuning** — Continuing to train a pretrained model on a smaller, focused dataset to adapt it to a task or style.
58. **Foundation Models** — Large models trained on broad data that can be adapted to many different tasks.
59. **Multi-Modal Models** — Models that work with more than one type of data, such as text, images and audio.

## Chapter 8: Limits and memory

60. **Hallucinations** — Outputs that sound confident and plausible but are false or unsupported.
61. **Inconsistencies** — Conflicting answers from a model to the same question, or to questions that mean the same thing.
62. **Mitigation Strategies** — Methods that reduce model errors, such as grounding answers in sources, clearer prompts, automated checks and human review. They lower the risk but do not remove it.
63. **Data Scarcity** — A shortage of enough high-quality data to train or evaluate a model well, for example in rare languages.
64. **API (Application Programming Interface)** — A defined way for one program to request data or services from another.
65. **Vector Databases** — Databases built to store embeddings and find the closest ones quickly.
66. **Similarity Search** — Finding the items whose embeddings are closest to a query, so results match by meaning and not only by exact words.
67. **Long-Term Memory** — Information that an AI application stores outside the model and retrieves in later sessions, often using a database.

## Chapter 9: Tools and people

68. **Open-Source AI** — AI released under terms that let anyone use, study, modify and share it. Many models described as open release only their weights.
69. **Closed-Source AI** — AI whose weights and code are kept private, with access usually offered through a product or an API.
70. **Hugging Face** — A company and online platform where people share and use AI models, datasets and demos.
71. **Transformers Library** — Hugging Face's open-source Python library for loading, running and training pretrained models.
72. **LangChain** — An open-source framework for building applications that connect language models with prompts, data and tools.
73. **AI as a Judge** — Using one AI model to evaluate the output of another. It scales well, but it can be biased and needs human checks.
74. **AI Strategist** — A person who decides where AI can create value in an organisation and plans how to adopt it responsibly.
75. **AI Developer** — A person who builds software features and applications that use AI models.
76. **AI Engineer** — A person who designs, deploys and maintains AI systems in production, including their data, evaluation and infrastructure.
