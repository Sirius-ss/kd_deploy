import numpy as np


def compressed_sparse_row(matrix_arrayy: np.ndarray):
    r, c = matrix_arrayy.shape
    # print(r,c)
    data = []
    indices = []
    indptr = [0]
    indptr_flag = 0
    for i in range(r):
        for j in range(c):
            if matrix_arrayy[i, j] != 0:
                data.append(int(matrix_arrayy[i, j]))
                indices.append(j)
                indptr_flag += 1
        indptr.append(indptr_flag)
    return {
        'data': data,
        'indices': indices,
        'indptr': indptr
    }


def decompressed_sparse_row(**kwargs):
    r = len(kwargs.get('indptr'))-1
    c = max(kwargs.get('indices'))+1
    matrix_arrayy = np.zeros((r, c))
    # print(matrix_arrayy)
    data = kwargs.get('data')
    indices = kwargs.get('indices')
    indptr = kwargs.get('indptr')
    current_p = 0
    for i in range(r):
        for j in range(c):
            if j == indices[current_p]:
                matrix_arrayy[i,j] = data[current_p]
                current_p += 1

            if current_p>=indptr[i+1]:
                break
    return matrix_arrayy

if __name__ == '__main__':
    matrix_array = np.array([[0, 1, 5, 7, 0], [0, 3, 0, 4, 0], [0, 9, 0, 2, 1]])
    result = compressed_sparse_row(matrix_array)
    print(decompressed_sparse_row(**result))







