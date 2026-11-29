import math
import os
import json
from pathlib import Path
from typing import Literal

TF_MODE = Literal["natural", "log", "log_avg", "boolean", "norm_max", "norm_length"]


TF_IDF_NORM_MODE = Literal["none", "euclid"]

def tf_norm_length(tf:int, document_length:int):
    return (tf/document_length)
def tf_norm_max(tf:int, max:int|float):
    return (tf/max)

def idf(document_num:int, document_with_t_num:int):
    if document_with_t_num == 0:
        return 0
    return math.log10(document_num/document_with_t_num)

def tf_idf(tf:float, idf:float):
    return tf*idf

def augmented_tf_idf(tf:float|int, idf:float, a:float=0.5):
    return (a+ (1-a)*tf)*idf

def log_tf(tf:float|int):
    if tf <= 0:
        tf = 1
    wf = 1+math.log10(tf) if tf > 0 else 0
    return wf

def log_avg_tf_idf(tf:float|int, avg_tf:float):
    if tf <= 0:
        tf = 1
    return (1+math.log10(tf))/(1+math.log10(avg_tf))

        

def compute_tf_idf_score(tfs:dict[int, float],idfs:list[int, float], document_length:int, tf_mode:TF_MODE):
   
      
    if tf_mode == "log":
        scores = {
            token: log_tf(tf) * idfs[token]
            for token, tf in tfs.items()
        }

    elif tf_mode == "log_avg":
        avg = sum(tfs.values()) / len(tfs)

        scores = {
            token: log_avg_tf_idf(tf, avg) * idfs[token]
            for token, tf in tfs.items()
        }

    elif tf_mode == "boolean":
        scores = {
            token: (1 if tf > 0 else 0) * idfs[token]
            for token, tf in tfs.items()
        }
    elif tf_mode == "norm_max":
        max_tf = max(tfs.values())
        scores = {
            token: tf_norm_max(tf, max_tf) * idfs[token]
            for token, tf in tfs.items()
        }   

    elif tf_mode == "norm_length":
        scores = {
            token: tf_norm_length(tf, document_length) * idfs[token]
            for token, tf in tfs.items()
        }  
    else:
        scores = {
            token: tf * idfs[token]
            for token, tf in tfs.items()
        }
    return scores


def get_title_by_filename(filename:str, folder:str|Path):
    document_filename, separator, line_number = filename.rpartition(":")
    if not separator:
        document_filename = filename
    path = os.path.join(folder, document_filename)
    with open(path, 'r', encoding="utf-8") as file:
        if separator:
            for current_line, line in enumerate(file, 1):
                if current_line == int(line_number):
                    return json.loads(line)["title"]
            raise IndexError(f"Line {line_number} not found in {path}")
        return json.load(file)["title"]



